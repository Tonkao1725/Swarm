"""Experimental-control implementation for Condition 1: Baseline.

Every Scout is an independent, memory-free reactive forager.  The only
persistent controller values are those needed to execute its *current* action
and the fixed nest cue shared by all experimental conditions.  In particular,
this module contains no visited-port history, route/breadcrumb, map, message
bus, or cross-trip preference.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import csv
import json
import math
from pathlib import Path
import random
from typing import Any

import numpy as np
from matplotlib.patches import Circle, FancyArrowPatch

from energy_sensor import RandomEndpointEnergySensor
from irsim_range_sensor import IRSimDirectionalRangeSensor
from motion_types import RobotPose
from c2_working_memory import CycleWorkingMemory, wrap as _wm_wrap
from c3_experience_memory import (
    SE2Pose as _EMPose, ScoutExperienceMemory, prune_loops as _em_prune_loops,
    path_length as _em_path_length, transform_route as _em_transform_route,
)
from nest_beacon_hardware import NODEMCU_ESP32_WROOM32_PROFILE, SimulatedNestRSSIModel
from home_observation import HomeObservation, HomeConfirmationPolicy


def _wrap(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


@dataclass
class ScoutState:
    scout_id: int
    rng: random.Random
    phase: str = "EXPLORE"
    # A C1 cycle is one Scout-local EXPLORE → ... → DELIVER lifecycle.  It is
    # deliberately independent of legacy development ``trip_id`` limits.
    cycle_id: int = 1
    completed_cycle_count: int = 0
    trip_id: int = 1
    started_trip_count: int = 1
    turn_remaining_rad: float = 0.0
    turn_reason: str = ""
    # Current-actuator-maneuver state only (identical in kind to
    # escape_direction/turn_remaining_rad below): true for exactly one
    # decision tick, immediately after a SOLAR_TURN_45 primitive completes,
    # to require one fresh-geometry forward/progress attempt before solar
    # guidance is re-arbitrated. It is never a location, a route, or
    # cross-tick/cross-cycle memory -- see _explore_command.
    solar_turn_progress_pending: bool = False
    # This is actuator state for one current obstacle-escape maneuver only.
    # It is cleared as soon as the current front geometry is traversable and
    # is never used as branch, route, or cross-trip information.
    escape_direction: float = 0.0
    escape_turn_count: int = 0
    distance_m: float = 0.0
    trip_distance_m: float = 0.0
    diagonal_turn_count: int = 0
    obstacle_turn_count: int = 0
    blocked_count: int = 0
    resource_found_count: int = 0
    collection_count: int = 0
    # Current payload only: not route, source-choice, or cross-trip memory.
    carried_harvest_energy: float = 0.0
    harvest_resource_id: str | None = None
    harvest_start_s: float | None = None
    harvest_elapsed_s: float = 0.0
    harvest_episode_count: int = 0
    total_harvested_energy: float = 0.0
    delivered_harvest_energy: float = 0.0
    last_delivered_energy: float = 0.0
    internal_energy: float = 3.0
    minimum_internal_energy: float = 3.0
    depleted: bool = False
    nest_withdrawn_energy: float = 0.0
    delivery_count: int = 0
    return_attempt_count: int = 0
    contact_stall_steps: int = 0
    contact_stalled: bool = False
    # A contact episode is the uninterrupted physical no-progress condition
    # currently being recovered.  It is deliberately separate from the total
    # count reported for a run: a recovery that demonstrably left the contact
    # must not consume the bounded budget of a later, independent contact.
    contact_recovery_episode_count: int = 0
    contact_recovery_count: int = 0
    recovery_stage: str = ""
    recovery_steps_remaining: int = 0
    # Evidence collected over the current bounded contact-recovery maneuver.
    # This is actuator progress only; it is discarded at completion and is
    # never used to identify a place, obstacle, or route.
    recovery_translation_m: float = 0.0
    recovery_rotation_rad: float = 0.0
    recovery_failure_detail: str = ""
    recovery_departure_steps: int = 0
    # Current obstacle-bypass maneuver only. Cleared as soon as a fresh scan
    # says that the nest cue can be pursued through a turn-safe local opening.
    bypass_active: bool = False
    bypass_departure_steps: int = 0
    # Reporting-only physical-motion detector. It never feeds navigation.
    # It is phase/action agnostic: persistent rotation without translation is
    # invalid whether it occurs in Explore or Return.
    stationary_rotation_steps: int = 0
    max_stationary_rotation_steps: int = 0
    persistent_stationary_turn_deadlock: bool = False
    previous_pose: RobotPose | None = None
    trip_start_s: float = 0.0
    collected_at_s: float | None = None
    trip_rows: list[dict[str, Any]] = field(default_factory=list)
    # C2 only.  When disabled this object remains empty and is never read by
    # any navigation branch, preserving C1's action/RNG sequence exactly.
    working_memory: CycleWorkingMemory | None = None
    wm_last_logged_target_size: int | None = None
    # F3 correction only: bounded current-cycle route-reacquisition state.
    # Tracks whether the active WM retrace target is yielding real local
    # progress; used only inside the working_memory_enabled WM branch of
    # _return_command and never read by any C1 branch.
    wm_target_lock: tuple[float, float] | None = None
    wm_target_lock_x_m: float = 0.0
    wm_target_lock_y_m: float = 0.0
    wm_stuck_ticks: int = 0
    wm_route_reacquisition_count: int = 0
    # S4 correction only: a bounded, Return-specific committed local
    # obstacle escape. When the WM heading arbitration finds forward
    # motion toward the active breadcrumb unsafe, this suspends heading
    # re-arbitration (and, structurally, wm_stuck_ticks accounting -- see
    # _return_command) until the Scout has physically displaced at least
    # self.return_obstacle_escape_min_translation_m (a physical/body
    # quantity -- deliberately NOT a WM storage parameter such as
    # memory.spacing_m; see tests/C2_PRE_FREEZE_REVIEW.md) from where the
    # escape began, or a bounded number of escape attempts is exhausted. This is
    # current-actuator-maneuver state only (same kind as escape_direction
    # above): a local-frame start position and an attempt counter, reset
    # on completion. It never stores an obstacle identity, a place, a
    # route, or cross-cycle/cross-trip information, and is read only
    # inside the working_memory_enabled branch of _return_command.
    return_obstacle_escape_active: bool = False
    return_obstacle_escape_start_x_m: float = 0.0
    return_obstacle_escape_start_y_m: float = 0.0
    return_obstacle_escape_attempts: int = 0
    # Boot/Home confirmation (common infrastructure -- C1 and C2 alike).
    # True only after this Scout's spawn pose has passed both the physical
    # Home-region containment check and the RSSI Home-confirmation
    # threshold; see BaselineSwarmRunner._environment_home_confirmed.
    boot_home_confirmed: bool = False
    # ---- C3 only. When disabled this object remains None and nothing below
    # is ever read by any C1/C2 branch, preserving their action/RNG sequence
    # exactly -- same discipline as `working_memory` above. See
    # docs/C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md.
    experience_memory: ScoutExperienceMemory | None = None
    # Persistent (NEVER cycle-reset) local SE(2) odometry accumulator,
    # EM-private. Built only from the same per-tick moved/heading_delta
    # values already computed for WM's own use -- never reads simulator
    # ground-truth pose directly. See PERSISTENT_SE2_ODOMETRY_DESIGN.md
    # Sections A-C.
    em_odom_x_m: float = 0.0
    em_odom_y_m: float = 0.0
    em_odom_heading_rad: float = 0.0
    # Snapshot of internal_energy at this cycle's start_cycle(), used only
    # to compute route_energy_cost at DELIVER (current cycle's own energy
    # spend, not a route/decision input).
    em_cycle_start_internal_energy: float = 0.0
    # Which stored resource tag (if any) HARVEST_COMPLETE captured this
    # cycle, read once at DELIVER before scout.harvest_resource_id is
    # cleared by the existing (unmodified) DELIVER handler.
    em_pending_resource_tag: str | None = None
    # C3 Mechanism Correctness Audit fix (Blocker 1): the outbound WM
    # breadcrumb route as a plain-tuple COPY, frozen at the HARVEST_COMPLETE
    # tick -- i.e. before scout.phase becomes "RETURN_HOME" and before any
    # RETURN_HOME tick can call memory.pop_if_reached()/skip_unreachable(),
    # both of which mutate (pop from) the live working_memory.entries list
    # during retrace. Reading scout.working_memory.entries again at DELIVER
    # time (the previous, incorrect approach) observes an arbitrary partial
    # remnant of the outbound path, not the genuine outbound route -- see
    # docs/C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md Section B. None whenever
    # experience_memory_enabled is False; never read outside that branch.
    em_frozen_outbound_route: list[tuple[float, float]] | None = None
    # EM-guided-EXPLORE replay bookkeeping (current-actuator-maneuver state
    # only, same kind as wm_target_lock/return_obstacle_escape_* above; all
    # cleared at cycle boundaries and read only inside the
    # experience_memory_enabled branch of _explore_command).
    em_target_lock: tuple[float, float] | None = None
    em_target_lock_x_m: float = 0.0
    em_target_lock_y_m: float = 0.0
    em_stuck_ticks: int = 0
    em_shortcut_target_index: int | None = None
    # C3 Mechanism Correctness Audit fix (Blocker 3): distance-improvement
    # bookkeeping for the CURRENT shortcut attempt only, all reset at
    # attempt-start and consumed once at success/abort. em_shortcut_start_*
    # is the Scout's own physical (WM-frame) position at the tick the
    # attempt began; em_shortcut_start_pointer is the stored-route index the
    # Scout was normally heading toward before the shortcut skipped ahead;
    # em_shortcut_travelled_m accumulates actual per-tick `moved` (the same
    # scalar already used for energy accounting) for every tick the Scout
    # spends pursuing the shortcut target -- never a straight-line estimate,
    # so any detour/safety-gate motion during the attempt is included.
    em_shortcut_start_x_m: float = 0.0
    em_shortcut_start_y_m: float = 0.0
    em_shortcut_start_pointer: int = 0
    em_shortcut_travelled_m: float = 0.0
    # Structured EM log events emitted by _em_guided_explore_command this
    # tick, drained and written to experience_memory_events.csv by run()'s
    # main loop (the same "ScoutState as the mutable channel back to run()'s
    # own CSV writers" pattern already used throughout this file -- commands
    # themselves never touch a CSV writer directly).
    em_log_events: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class ESP32NestBeaconModel:
    """Environment-owned common Nest beacon SIM ADAPTER -- REPLACES the
    previous unitless `IdealizedRSSILikeNestBeacon` (2026-08-27, sim-to-real
    RF hardware alignment task; see
    docs/ESP32_WROOM32_RSSI_SIM_TO_REAL_MODEL.md and
    docs/NEST_BEACON_HARDWARE_PROFILE.md).

    This is the SIMULATION side of the Home-observation boundary: it
    produces a dBm-compatible RSSI scalar from simulation geometry via
    `nest_beacon_hardware.SimulatedNestRSSIModel` -- a SIMULATED RSSI
    SENSOR MODEL, not a claim of matching the real NodeMCU Beacon's RSSI
    at the same physical distance (Sim-to-Real here means shared
    CONTROLLER CODE, not matched geometry -- see
    docs/SIM_TO_REAL_SOFTWARE_ARCHITECTURE.md). No geometric
    sim-to-real scale conversion appears in this class's causal path
    (Test PORT-1).

    The environment retains the physical nest position solely to compute
    the distance fed to the sensor model. The behavioral controller
    receives only the return value of :meth:`sample` (or
    :meth:`sample_at_distance`), never this object, its x/y, a bearing, or
    a distance. A real deployment would instead read the ESP32's actual
    RSSI directly (`home_observation.RealHomeAdapterStub`).

    SIMULATION: this dBm value is a deterministic analytical estimate,
    intentionally omitting fading/shadowing/wall-attenuation noise (none
    is added without sourced measurement data). Real Wi-Fi may diffract
    around or penetrate maze walls in ways this free-space model does not
    capture -- and simulation distance is not required to correspond to
    any specific real-world distance.
    REAL ROBOT: the Nest ESP32 transmits an actual physical Beacon; the
    Scout's radio reports true RSSI in dBm, subject to real multipath,
    attenuation, and noise this development model does not model. Any
    Home-confirmation threshold used on real hardware must be calibrated
    empirically from the physical Nest hardware/environment (see "Future
    physical calibration plan" in docs/NEST_BEACON_HARDWARE_PROFILE.md),
    independently of whatever threshold the simulation uses.
    """

    nest_x_m: float
    nest_y_m: float
    propagation: SimulatedNestRSSIModel

    def sample_at_distance(self, distance_sim_m: float) -> float:
        return self.propagation.received_power_dbm(distance_sim_m)

    def sample(self, pose: RobotPose) -> float:
        distance = math.hypot(pose.x_m - self.nest_x_m, pose.y_m - self.nest_y_m)
        return self.sample_at_distance(distance)


# Common infrastructure (identical for C1 and C2): the Nest/Home is defined
# by the environment's own configured Scout start layout, not read back from
# any specific Scout's simulated pose.  These are the same coordinates
# `_add_scouts` places Scouts at; keeping one source of truth removes the
# previous "Nest position = Scout0's spawn pose" dependency.
_ROBOT_RADIUS_M = 0.25
_SCOUT_START_STATES = [
    [1.00, 1.00, 0.0], [1.80, 1.00, 0.0], [2.60, 1.00, 0.0],
    [3.35, 1.00, 0.0],
]


class BaselineSwarmRunner:
    """Run Condition 1 without any learning or inter-Scout communication."""

    def __init__(
        self, *, env, run_dir: Path, energy_sensor: RandomEndpointEnergySensor,
        seed: int, scout_count: int, duration_s: float, trip_count: int,
        render_enabled: bool, mission_mode: str = "trip_limited",
        nest_energy_target: int | None = None, harvest_payload_target: float = 1.0,
        internal_energy_capacity: float = 3.0, initial_internal_energy: float = 3.0,
        energy_cost_per_encoder_distance: float = 0.01,
        working_memory_enabled: bool = False,
        experience_memory_enabled: bool = False,
        development_task_observation: bool = False,
        development_environment_accounting: bool = False,
        development_task_transactions: bool = False,
        development_recovery_guard: bool = False,
        development_recovery_static_fixture: bool = False,
        development_wm_local_motion: bool = False,
    ) -> None:
        if scout_count < 2:
            raise ValueError("Baseline swarm requires at least two Scouts")
        if trip_count < 1:
            raise ValueError("Baseline swarm requires at least one trip")
        self.env = env
        self.run_dir = run_dir
        self.energy_sensor = energy_sensor
        self.development_task_observation = bool(development_task_observation)
        self.development_environment_accounting = bool(development_environment_accounting)
        if self.development_environment_accounting and not self.development_task_observation:
            raise ValueError("Stage 2 accounting requires the Stage 1 observation opt-in")
        self.development_task_transactions = bool(development_task_transactions)
        if self.development_task_transactions and not (self.development_task_observation and self.development_environment_accounting):
            raise ValueError("Stage 3 requires Stage 1 observation and Stage 2 accounting")
        self.development_recovery_guard = bool(development_recovery_guard)
        self.development_recovery_static_fixture = bool(development_recovery_static_fixture)
        if self.development_recovery_guard and not self.development_task_transactions:
            raise ValueError("Stage 4 requires the Stage 1-3 opt-ins")
        if self.development_recovery_static_fixture and not self.development_recovery_guard:
            raise ValueError("Static recovery fixture requires Stage 4")
        self.development_wm_local_motion = bool(development_wm_local_motion)
        if self.development_wm_local_motion and not self.development_recovery_guard:
            raise ValueError("Stage 5 requires Stage 1-4 opt-ins")
        self.seed = int(seed)
        self.scout_count = int(scout_count)
        self.duration_s = float(duration_s)
        self.trip_count = int(trip_count)
        self.mission_mode = str(mission_mode)
        self.nest_energy_target = nest_energy_target
        self.harvest_payload_target = float(harvest_payload_target)
        self.internal_energy_capacity = float(internal_energy_capacity)
        self.initial_internal_energy = float(initial_internal_energy)
        self.energy_cost_per_encoder_distance = float(energy_cost_per_encoder_distance)
        self.working_memory_enabled = bool(working_memory_enabled)
        # C3 requires WM ON (see experiment_modes.py's EXPERIENCE_MEMORY
        # config); EM must never be reachable while WM is off, so this is a
        # hard invariant, not a silent auto-enable.
        if experience_memory_enabled and not working_memory_enabled:
            raise ValueError("experience_memory_enabled requires working_memory_enabled")
        self.experience_memory_enabled = bool(experience_memory_enabled)
        self.nest_energy = 0.0
        self.gross_delivered_energy = 0.0
        self.total_nest_withdrawal = 0.0
        if self.harvest_payload_target <= 0.0:
            raise ValueError("harvest_payload_target must be positive")
        if self.mission_mode not in {"research", "trip_limited"}:
            raise ValueError("mission_mode must be 'research' or 'trip_limited'")
        if self.mission_mode == "research" and (
            self.nest_energy_target is None or self.nest_energy_target < 1
        ):
            raise ValueError("Research mission mode requires NEST_ENERGY_TARGET >= 1")
        self.render_enabled = bool(render_enabled)
        self.safe_front_m = 0.72
        # A 0.25 m radius body needs lateral room to rotate at a wall corner.
        # This is distinct from forward stopping distance: it guards a
        # requested 45° body turn from clipping the turn-side obstacle.
        self.turn_side_clearance_m = 0.42
        # HISTORICAL / UNUSED BY CONFIRMATION LOGIC: this was previously the
        # tight arrival-point radius used by _environment_nest_reached.
        # Audited (tests/C2_CANONICAL_HOME_ARRIVAL_REPORT.md): it never
        # represented a real physical docking mechanism -- only a historical
        # arrival-point approximation -- and there is no requirement that a
        # Scout return to one tiny docking point. Nest arrival now uses the
        # single canonical _environment_home_confirmed predicate
        # (self.home_region_radius_m + self.home_signal_threshold) instead.
        # Kept defined, unused, only so any external reference to this
        # attribute name does not break.
        self.nest_delivery_radius_m = 0.12
        self.turn_angle_rad = math.radians(45.0)
        self.angular_speed_radps = 0.90
        self.linear_speed_mps = 0.22
        # A bypass must leave the current corner geometry before it may be
        # re-arbitrated.  Derive the bound from the already-established
        # body-safe front clearance rather than an ungrounded tick constant.
        self.bypass_departure_step_count = int(math.ceil(
            self.safe_front_m / (self.linear_speed_mps * self.env.step_time)
        ))
        # Two complete 360-degree scans at 45-degree primitives without any
        # translation is a controller pathology, not a slow baseline trial.
        self.return_stationary_turn_limit = 2 * 8 * int(math.ceil(
            self.turn_angle_rad / (self.angular_speed_radps * self.env.step_time)
        ))
        # One complete local 360-degree scan may be a valid current-clearance
        # maneuver. A second scan without any departure must yield/back off;
        # otherwise two nearby bodies can keep each other in clearance limbo.
        self.escape_turn_limit = 8
        # S4 correction (Return committed-obstacle-escape): the minimum
        # physical displacement required to consider a local obstacle
        # conflict genuinely escaped. This is deliberately a body/physical
        # quantity -- the robot's own radius -- not a Working Memory
        # storage parameter. WM breadcrumb spacing (memory.spacing_m) and
        # this physical clearance distance are different concepts and must
        # not be coupled: changing one must never implicitly change the
        # other (see tests/C2_PRE_FREEZE_REVIEW.md, Test FREEZE-1). The
        # numeric value is unchanged from the prior implementation
        # (0.25 m) because it happens to equal _ROBOT_RADIUS_M, not
        # because of any dependency on it.
        self.return_obstacle_escape_min_translation_m = _ROBOT_RADIUS_M
        # Display-only marker for visual replay.  It has no IR-SIM body and
        # never participates in collision, sensing, or controller state.
        self._display_energy_markers: list[Circle] = []
        # IR-SIM's stock velocity glyph is 0.40 m long regardless of robot
        # size.  Use a display-only, physical-scale heading marker instead.
        self._display_heading_arrows: list[FancyArrowPatch] = []
        self._add_scouts()
        self.sensors = [
            IRSimDirectionalRangeSensor(env=env, range_max_m=5.0, robot_id=i)
            for i in range(self.scout_count)
        ]
        # This is environment-only geometry.  It is used to synthesize a
        # common scalar RSSI-like signal and to score physical Nest arrival;
        # no Scout/controller receives the position, bearing, or distance.
        #
        # The Nest/Home center is derived from the environment's own
        # configured Scout start layout (the same _SCOUT_START_STATES
        # _add_scouts placed Scouts at), NOT read back from any specific
        # Scout's simulated pose.  Previously this read `self._pose(env, 0)`
        # (Scout0's post-spawn pose), making the Nest position an accidental
        # function of Scout0's identity.  See
        # docs/COMMON_NEST_INITIALIZATION_DESIGN.md.
        nest_x_m, nest_y_m = self._home_center()
        # Hardware profile: NodeMCU ESP32-class Nest Beacon (classic
        # ESP32-WROOM-32 radio profile), PROVISIONAL_UNTIL_BOARD_MARKING_VERIFIED
        # -- see docs/NEST_BEACON_HARDWARE_PROFILE.md. This is a REAL
        # HARDWARE REFERENCE record, kept for the eventual real-robot
        # implementation; the ACTIVE simulation RSSI model below does NOT
        # apply any geometric sim-to-real scale conversion (Sim-to-Real
        # here means shared controller CODE, not matched geometry -- see
        # docs/SIM_TO_REAL_SOFTWARE_ARCHITECTURE.md, Test PORT-1/PORT-11).
        self.hardware_profile = NODEMCU_ESP32_WROOM32_PROFILE
        self._nest_beacon = ESP32NestBeaconModel(
            nest_x_m=nest_x_m, nest_y_m=nest_y_m,
            propagation=SimulatedNestRSSIModel(profile=self.hardware_profile),
        )
        # ONE canonical Home/Nest confirmation geometry, reused for Boot,
        # Return arrival, and depleted-at-Nest restoration alike
        # (`_environment_home_confirmed` -- docs/COMMON_NEST_INITIALIZATION_DESIGN.md,
        # tests/C2_CANONICAL_HOME_ARRIVAL_REPORT.md). self.home_region_radius_m
        # is derived, not guessed, from the actual configured Scout start
        # layout and robot radius -- this is the simulation's OWN
        # experimentally appropriate NestRegion; it is not, and is not
        # required to be, a scaled mapping of the real 25x25 cm Nest (see
        # docs/NEST_BEACON_HARDWARE_PROFILE.md "Nest 25x25 cm status").
        # self.home_signal_threshold is a SIMULATION_DEVELOPMENT_THRESHOLD
        # (dBm), derived so every point on that boundary also satisfies
        # RSSI confirmation -- NOT a real NodeMCU hardware threshold. This
        # is explicitly DEVELOPMENT/PROVISIONAL geometry (a circle, not a
        # formally specified physical Nest boundary) -- verified safe
        # against the current maze's walls (no reachable point inside this
        # radius requires crossing a wall), but not frozen as a final
        # research Nest shape. Every experimental Condition uses this same
        # region (Test RF-10/PORT-10).
        starts_used = _SCOUT_START_STATES[: self.scout_count]
        self.home_region_radius_m = (
            max(math.hypot(s[0] - nest_x_m, s[1] - nest_y_m) for s in starts_used)
            + _ROBOT_RADIUS_M
        )
        self.home_signal_threshold = self._nest_beacon.sample_at_distance(self.home_region_radius_m)
        # PORTABLE_CORE: the actual Home-confirmed decision logic. Contains
        # no IR-SIM/world-pose/hardware-profile dependency -- see
        # home_observation.py and docs/SIM_TO_REAL_SOFTWARE_ARCHITECTURE.md.
        self._home_policy = HomeConfirmationPolicy(threshold_dbm=self.home_signal_threshold)
        self.scouts = [
            ScoutState(
                scout_id=i,
                rng=random.Random(self.seed + 104729 * i),
                internal_energy=self.initial_internal_energy,
                minimum_internal_energy=self.initial_internal_energy,
                working_memory=CycleWorkingMemory(enabled=self.working_memory_enabled,
                    local_motion=self.development_wm_local_motion),
                experience_memory=(
                    ScoutExperienceMemory(enabled=self.experience_memory_enabled, scout_id=i)
                    if self.experience_memory_enabled else None
                ),
                em_cycle_start_internal_energy=self.initial_internal_energy,
            )
            for i in range(self.scout_count)
        ]

    def _add_scouts(self) -> None:
        # These are separated start locations within the common nest-side
        # corridor.  Each Scout receives the same stateless nest-cue mechanism
        # that the pre-existing single-robot baseline uses.  Shared with the
        # environment-owned Nest/Home center computation (_home_center) so
        # there is exactly one source of truth for where Scouts are placed.
        starts = _SCOUT_START_STATES
        if self.scout_count > len(starts):
            raise ValueError("Baseline swarm currently supports at most 4 Scouts")
        self.env.robot_list[0]._state = np.asarray(starts[0], dtype=float).reshape(3, 1)
        extras = []
        for scout_id, state in enumerate(starts[1:self.scout_count], start=1):
            extras.append(self.env.create_robot(
                name=f"Scout-{scout_id}", kinematics={"name": "diff"},
                shape={"name": "circle", "radius": _ROBOT_RADIUS_M}, state=state,
                vel_max=[0.80, 1.00], color=["b", "m", "c"][scout_id - 1],
                sensors=[{"name": "lidar2d", "range_min": 0.05, "range_max": 5.0,
                          "angle_range": math.pi, "number": 181, "noise": False,
                          "alpha": 0.10}],
                # Hide IR-SIM's fixed-size (0.4 m) velocity glyph.  It is
                # visually larger than the 0.10 m physical-scale robot.
                plot={"show_trail": False, "show_sensor": False, "show_goal": False,
                      "show_arrow": False},
            ))
        if extras:
            self.env.add_objects(extras)

    def _draw_energy_marker(self) -> None:
        """Keep every persistent C1 source visible in rendered replays."""
        if not self.render_enabled:
            return
        import matplotlib.pyplot as plt

        figure = plt.gcf()
        if not figure.axes:
            return
        axes = figure.axes[0]
        palette = [("yellow", "goldenrod"), ("orange", "saddlebrown"), ("gold", "darkorange")]
        while len(self._display_energy_markers) < len(self.energy_sensor.endpoints):
            index = len(self._display_energy_markers)
            endpoint = self.energy_sensor.endpoints[index]
            facecolor, edgecolor = palette[index % len(palette)]
            self._display_energy_markers.append(Circle(
                (endpoint.x_m, endpoint.y_m), self.energy_sensor.visible_marker_radius_m,
                facecolor=facecolor, edgecolor=edgecolor, linewidth=1.5, zorder=100,
            ))
        for marker in self._display_energy_markers:
            if marker not in axes.patches:
                axes.add_patch(marker)

    def _draw_scout_heading_markers(self) -> None:
        """Draw one display-only, maze-scale heading arrow per Scout."""
        if not self.render_enabled:
            return
        import matplotlib.pyplot as plt

        figure = plt.gcf()
        if not figure.axes:
            return
        axes = figure.axes[0]
        marker_length_m = 0.30
        while len(self._display_heading_arrows) < self.scout_count:
            arrow = FancyArrowPatch(
                (0.0, 0.0), (0.0, 0.0),
                arrowstyle="-|>", mutation_scale=9,
                linewidth=1.2, color="gold", zorder=110,
            )
            self._display_heading_arrows.append(arrow)
            axes.add_patch(arrow)
        for scout_id, arrow in enumerate(self._display_heading_arrows):
            pose = self._pose(self.env, scout_id)
            # Red is a visual-only carrying indicator.  It reads the current
            # physical carry state; it is not fed back into any controller
            # decision, memory, or inter-Scout communication.
            carrying_energy = (
                self.scouts[scout_id].carried_harvest_energy > 0.0
                and self.scouts[scout_id].phase == "RETURN_HOME"
            )
            arrow.set_color("red" if carrying_energy else "gold")
            arrow.set_positions(
                (pose.x_m, pose.y_m),
                (
                    pose.x_m + marker_length_m * math.cos(pose.theta_rad),
                    pose.y_m + marker_length_m * math.sin(pose.theta_rad),
                ),
            )

    @staticmethod
    def _pose(env, scout_id: int) -> RobotPose:
        value = np.asarray(env.robot_list[scout_id]._state, dtype=float).reshape(-1)
        return RobotPose(float(value[0]), float(value[1]), float(value[2]))

    def _home_center(self) -> tuple[float, float]:
        """Environment-owned Nest/Home center: the centroid of the actual
        configured Scout start layout for this run's scout_count.

        This is a compile-time-known geometric constant derived from
        `_SCOUT_START_STATES`, not a value read back from any specific
        Scout's simulated pose -- removing the previous accidental
        dependency on Scout0's identity/pose.  See
        docs/COMMON_NEST_INITIALIZATION_DESIGN.md.
        """
        starts_used = _SCOUT_START_STATES[: self.scout_count]
        cx = sum(s[0] for s in starts_used) / len(starts_used)
        cy = sum(s[1] for s in starts_used) / len(starts_used)
        return cx, cy

    def _environment_home_confirmed(self, pose: RobotPose) -> tuple[bool, float, bool]:
        """SIM ADAPTER + PORTABLE_CORE call site -- the ONE canonical
        Home/Nest confirmation path (common infrastructure -- C1 and C2
        alike). Reused verbatim for:
          - Boot/Home confirmation (`.run()`'s pre-loop sequence)
          - Return arrival (`_environment_nest_reached`)
          - depleted-at-Nest restoration (`_depleted_scout_can_be_restored`,
            via `_environment_nest_reached`)
        so no code path can drift onto a slightly different Home rule.

        This method is the SIM ADAPTER: it is the only place world pose
        and the Nest beacon/region are read to build a `HomeObservation`
        (`nest_presence`, `rssi_dbm`). The actual HOME_CONFIRMED decision
        is then made by `self._home_policy.evaluate(...)`
        (`home_observation.HomeConfirmationPolicy`) -- backend-independent
        code with no IR-SIM or world-coordinate dependency (Test
        PORT-3/PORT-8). A real deployment would build the same
        `HomeObservation` from real sensors/radio (see
        `home_observation.RealHomeAdapterStub`) and hand it to the exact
        same policy class.

        Returns (home_confirmed, rssi_scalar, physical_region_ok) for
        backward-compatible call-site/event-logging use; the caller
        receives only these three values, never the beacon object, its
        x/y, a bearing, or a distance -- RSSI is confirmation-only and
        never steers navigation (Test HOME-4/HOME-13, RF-9/PORT-6/PORT-7).

        self.home_region_radius_m is the simulation's OWN experimentally
        appropriate NestRegion (a circle derived from the configured Scout
        start layout) -- it is NOT required to be a scaled mapping of the
        real 25x25 cm Nest (docs/SIM_TO_REAL_SOFTWARE_ARCHITECTURE.md). It
        is verified, by direct line-of-sight sampling against the actual
        maze wall geometry, to contain no point that requires crossing a
        wall to reach from the Nest center in the CURRENT maze
        (`config/robot_world.yaml`) -- not a general guarantee for a
        different maze or radius.
        """
        nest_presence = math.hypot(
            pose.x_m - self._nest_beacon.nest_x_m, pose.y_m - self._nest_beacon.nest_y_m
        ) <= self.home_region_radius_m
        rssi = self._nest_beacon.sample(pose)
        observation = HomeObservation(nest_presence=nest_presence, rssi_dbm=rssi)
        home_confirmed = self._home_policy.evaluate(observation)
        return home_confirmed, rssi, nest_presence

    def _start_turn(self, scout: ScoutState, direction: float, reason: str) -> None:
        scout.turn_remaining_rad = direction * self.turn_angle_rad
        scout.turn_reason = reason
        scout.diagonal_turn_count += 1
        if reason == "OBSTACLE_ESCAPE_TURN_45":
            scout.obstacle_turn_count += 1

    def _continue_turn(self, scout: ScoutState) -> tuple[float, float, str]:
        sign = 1.0 if scout.turn_remaining_rad > 0.0 else -1.0
        delta = min(abs(scout.turn_remaining_rad), self.angular_speed_radps * self.env.step_time)
        scout.turn_remaining_rad -= sign * delta
        if abs(scout.turn_remaining_rad) < 1e-9:
            scout.turn_remaining_rad = 0.0
        # Scale the final control period instead of applying a full angular
        # velocity after the requested 45 degrees has almost completed.
        # This makes every completed local turn 45° rather than ~46.4°.
        return 0.0, sign * delta / self.env.step_time, scout.turn_reason

    def _record_physical_stationary_rotation(
        self, scout: ScoutState, *, moved_m: float, turned: bool,
        angular_velocity_radps: float,
    ) -> None:
        """Classify sustained physical rotation without departure.

        This is reporting-only safety validation.  It deliberately uses no
        phase or action label, so a renamed controller action cannot hide a
        persistent Explore or Return deadlock.
        """
        if abs(angular_velocity_radps) > 1e-9 and turned and moved_m < 1e-7:
            scout.stationary_rotation_steps += 1
            scout.max_stationary_rotation_steps = max(
                scout.max_stationary_rotation_steps, scout.stationary_rotation_steps
            )
            if scout.stationary_rotation_steps >= self.return_stationary_turn_limit:
                scout.persistent_stationary_turn_deadlock = True
        else:
            scout.stationary_rotation_steps = 0

    def _clear_escape(self, scout: ScoutState) -> None:
        scout.escape_direction = 0.0
        scout.escape_turn_count = 0

    def _obstacle_escape_command(self, scout: ScoutState, snapshot) -> tuple[float, float, str]:
        """Complete one local turn-side maneuver using only live geometry.

        Re-evaluating the larger side after every 45° was shown by the run log
        to select the opposite side at two adjacent headings, producing an
        in-place two-heading oscillation.  Once a side is chosen from the
        *current* scan, retain it only until a forward-safe heading is found.
        This is equivalent to completing a single motor maneuver, not storing
        a visited route or a preference.
        """
        if scout.turn_remaining_rad:
            return self._continue_turn(scout)

        # A front-clear beam alone is insufficient near a wall endpoint: the
        # circular body can side-swipe the corner on the next forward tick.
        # Use the same current side-clearance rule as normal exploration
        # before an obstacle-escape maneuver may commit to translation.
        if (
            snapshot.front_m > self.safe_front_m
            and min(snapshot.left_m, snapshot.right_m)
            >= self.turn_side_clearance_m
        ):
            self._clear_escape(scout)
            return self.linear_speed_mps, 0.0, "OBSTACLE_ESCAPE_FORWARD"
        if scout.escape_direction == 0.0:
            scout.escape_direction = 1.0 if snapshot.left_m >= snapshot.right_m else -1.0
        scout.escape_turn_count += 1
        if (not getattr(self, 'development_recovery_guard', False)
                and scout.escape_turn_count > self.escape_turn_limit):
            # A full local scan did not expose a traversable segment. Yield
            # with a bounded reverse maneuver, then take a fresh local scan.
            # This retains only the current safety episode; no peer, location,
            # obstacle, branch, or route is recorded.
            scout.escape_direction = 0.0
            scout.escape_turn_count = 0
            scout.recovery_stage = "BACK_OFF"
            scout.recovery_steps_remaining = self.bypass_departure_step_count
            scout.recovery_translation_m = 0.0
            scout.recovery_rotation_rad = 0.0
            return -self.linear_speed_mps, 0.0, "CLEARANCE_YIELD_BACK_OFF"
        self._start_turn(scout, scout.escape_direction, "OBSTACLE_ESCAPE_TURN_45")
        return self._continue_turn(scout)

    def _begin_clear_side_turn(self, scout: ScoutState, snapshot, reason: str) -> tuple[float, float, str]:
        direction = 1.0 if snapshot.left_m >= snapshot.right_m else -1.0
        scout.escape_direction = direction
        scout.escape_turn_count += 1
        self._start_turn(scout, direction, reason)
        return self._continue_turn(scout)

            # ``front_m`` is deliberately the minimum of the ±20 degree
            # body-leading beams.  A clear centre ray alone can pass a corner
            # that the 0.25 m circular body will clip, so it must never
            # authorize a straight recovery/bypass departure by itself.
    def _contact_recovery_command(self, scout: ScoutState, snapshot) -> tuple[float, float, str]:
        """Bounded stateless recovery after simulator contact/no-progress.

        This is a current actuator maneuver: back off briefly, then choose a
        turn from the newly sampled local clearances.  It contains no record
        of the obstacle, previous route, or previous decision once complete.
        """
        if getattr(self, 'development_recovery_guard', False):
            raise RuntimeError('Historical recovery is forbidden in Stage 4')
        # IR-SIM's ``collision_mode: stop`` retains the contact report and
        # stop latch from the preceding overlap.  Clear both only while this
        # bounded safety maneuver is being evaluated.  The next physics step
        # still recomputes collision for the commanded pose and immediately
        # reasserts either flag if the body remains in contact, so this never
        # authorizes passage through a wall.
        robot = self.env.robot_list[scout.scout_id]
        robot.stop_flag = False
        robot.collision_flag = False
        if scout.recovery_stage == "BACK_OFF":
            scout.recovery_steps_remaining -= 1
            if scout.recovery_steps_remaining <= 0:
                scout.recovery_stage = "REORIENT"
            return -self.linear_speed_mps, 0.0, "CONTACT_RECOVERY_BACK_OFF"
        if scout.recovery_stage == "REORIENT":
            direction = 1.0 if snapshot.left_m >= snapshot.right_m else -1.0
            scout.escape_direction = direction
            self._start_turn(scout, direction, "CONTACT_RECOVERY_TURN_45")
            scout.recovery_stage = "TURNING"
            return self._continue_turn(scout)
        if scout.recovery_stage == "TURNING":
            if scout.turn_remaining_rad:
                return self._continue_turn(scout)
            # Completion is assessed after the command has passed through
            # physics in ``run``.  It must not mean merely that the intended
            # tick sequence has elapsed.
            scout.recovery_stage = "VERIFY"
        if scout.recovery_stage == "VERIFY":
            return 0.0, 0.0, "CONTACT_RECOVERY_VERIFY"
        return 0.0, 0.0, "CONTACT_RECOVERY_VERIFY"

    def _recovery_physically_succeeded(self, scout: ScoutState) -> bool:
        """Require measured recovery motion and a collision-free current body."""
        robot = self.env.robot_list[scout.scout_id]
        return (
            scout.recovery_translation_m >= 0.003
            and scout.recovery_rotation_rad >= math.radians(10.0)
            and not bool(robot.collision)
            and not bool(robot.stop_flag)
        )

    def _forward_body_clearance_safe(self, snapshot, sensor) -> bool:
        """Require local clearance for the circular body, not only its nose.

        The three cardinal ToF beams can miss the endpoint of a wall while a
        circular robot clips that corner on the next forward tick.  Two fresh
        +/-45 degree rays close that body-clearance gap.  This is a current
        sensor gate only: it retains neither an obstacle location nor a past
        choice.
        """
        if snapshot.front_m <= self.safe_front_m:
            return False
        corner_clearance = self.turn_side_clearance_m + (
            self.linear_speed_mps * self.env.step_time
        )
        for offset in (-math.pi / 4.0, math.pi / 4.0):
            ray, _, inside, valid = sensor.ray_distance(offset)
            if inside and valid and ray <= corner_clearance:
                return False
        return True

    _EM_WAYPOINT_TOLERANCE_M = 0.28  # matches CycleWorkingMemory.pop_if_reached's own default tolerance

    def _em_guided_explore_command(self, scout: ScoutState, snapshot, sensor) -> tuple[float, float, str] | None:
        """C3 only. Physically drive toward the Scout's own selected,
        SE(2)-transformed Experience route, with a bounded local shortcut
        lookahead (amendment doc Section B/C). Reads only the LIVE
        current-cycle WM pose (memory.x_m/y_m/heading_rad) -- the same
        already-permitted read the WM-retrace branch of _return_command
        uses -- never simulator ground-truth pose. Returns None to signal
        "fall through to plain C2 EXPLORE this tick" (route exhausted or
        replay abandoned); RETURN_HOME is never affected by anything here.
        """
        em = scout.experience_memory
        memory = scout.working_memory
        if em is None or memory is None or not memory.is_valid or not em.active_route:
            return None
        cur_x, cur_y = memory.x_m, memory.y_m

        target_index = (
            scout.em_shortcut_target_index if scout.em_shortcut_target_index is not None
            else em.active_route_pointer
        )
        target = em.current_target(target_index)
        if target is None:
            em.abandon_replay()
            return None

        if math.hypot(cur_x - target[0], cur_y - target[1]) <= self._EM_WAYPOINT_TOLERANCE_M:
            was_shortcut = scout.em_shortcut_target_index is not None
            if was_shortcut:
                # Mechanism Correctness Audit fix (Blocker 3): compute the
                # distance actually improved BEFORE commit_reach() advances
                # the pointer -- reaching target_index is navigation success
                # only; it is not by itself proof of a shorter route. Original
                # = the stored-route distance the Scout would have walked
                # from its own attempt-start position through every skipped
                # waypoint up to target_index. Actual = physically travelled
                # distance accumulated tick-by-tick for this attempt.
                original_segment_distance = _em_path_length(
                    [(scout.em_shortcut_start_x_m, scout.em_shortcut_start_y_m)]
                    + em.active_route[scout.em_shortcut_start_pointer:target_index + 1]
                )
                actual_shortcut_distance = scout.em_shortcut_travelled_m
                distance_saved = original_segment_distance - actual_shortcut_distance
            em.commit_reach(target_index)
            if was_shortcut:
                em.shortcut_success_count += 1
                scout.em_log_events.append({
                    "event": "EXPERIENCE_SHORTCUT_SUCCESS", "experience_id": em.active_experience_id,
                    "target_index": target_index,
                })
                # Distinct derived event -- only emitted when the shortcut
                # actually saved distance (not merely reached the waypoint).
                # EXPERIENCE_SHORTCUT_SUCCESS's existing meaning (navigation
                # success) is left untouched above.
                if distance_saved > 0.0:
                    em.shortcut_distance_improved_count += 1
                    scout.em_log_events.append({
                        "event": "EXPERIENCE_SHORTCUT_IMPROVED_ROUTE", "experience_id": em.active_experience_id,
                        "target_index": target_index,
                        "original_segment_distance_m": original_segment_distance,
                        "actual_shortcut_distance_m": actual_shortcut_distance,
                        "shortcut_distance_saved_m": distance_saved,
                    })
                else:
                    scout.em_log_events.append({
                        "event": "EXPERIENCE_SHORTCUT_NO_IMPROVEMENT", "experience_id": em.active_experience_id,
                        "target_index": target_index,
                        "original_segment_distance_m": original_segment_distance,
                        "actual_shortcut_distance_m": actual_shortcut_distance,
                        "shortcut_distance_saved_m": distance_saved,
                    })
                scout.em_shortcut_travelled_m = 0.0
            scout.em_shortcut_target_index = None
            scout.em_target_lock = None
            scout.em_stuck_ticks = 0
            return 0.0, 0.0, "EM_WAYPOINT_REACHED"

        # Progress/stuck tracking -- mirrors WM's own F3 route-reacquisition
        # pattern exactly (same bounded-tick constant, same lock-and-measure
        # shape), applied here to the EM-guided target instead.
        if scout.em_target_lock != target:
            scout.em_target_lock = target
            scout.em_target_lock_x_m, scout.em_target_lock_y_m = cur_x, cur_y
            scout.em_stuck_ticks = 0
        else:
            progressed = math.hypot(
                cur_x - scout.em_target_lock_x_m, cur_y - scout.em_target_lock_y_m
            ) >= memory.spacing_m
            if progressed:
                scout.em_target_lock_x_m, scout.em_target_lock_y_m = cur_x, cur_y
                scout.em_stuck_ticks = 0
            else:
                scout.em_stuck_ticks += 1

        if scout.em_stuck_ticks >= self.return_stationary_turn_limit:
            if scout.em_shortcut_target_index is not None:
                # Nested fallback (amendment doc Section E): abandon only
                # the SHORTCUT attempt, fall back to plain waypoint-by-
                # waypoint EM replay -- do NOT abandon EM guidance entirely.
                em.shortcut_abort_count += 1
                # Shortcut Fallback Correction: remember this exact
                # (source_pointer, target_index) candidate failed, for the
                # REST OF THIS REPLAY EPISODE ONLY (cleared by
                # start_cycle()/abandon_replay() -- never persisted, never
                # touches confidence/route/eviction). This is what stops the
                # very next tick from immediately re-selecting the identical
                # blocked shortcut below.
                em.blocked_shortcut_pairs.add((scout.em_shortcut_start_pointer, target_index))
                scout.em_log_events.append({
                    "event": "EXPERIENCE_SHORTCUT_ABORT", "experience_id": em.active_experience_id,
                    "target_index": target_index, "reason": "stuck_bounded_ticks",
                })
                scout.em_shortcut_target_index = None
                scout.em_shortcut_travelled_m = 0.0
                scout.em_target_lock = None
                scout.em_stuck_ticks = 0
                # Resolution tick: zero motion, same shape as every other
                # resolution branch in this function (WAYPOINT_REACHED,
                # ordinary REPLAY_ABORT). The NEXT call re-enters at the top
                # with em_shortcut_target_index=None -- target_index/target
                # resolve to the plain pointer target (ordinary
                # waypoint-by-waypoint replay resumes), and the
                # shortcut-selection block below will re-evaluate the SAME
                # window but decline it via blocked_shortcut_pairs, instead
                # of immediately re-attempting the identical candidate.
                return 0.0, 0.0, "EM_SHORTCUT_ABORT_FALLBACK"
            # Ordinary EM replay itself is stuck -- broader fallback: abandon
            # EM guidance entirely for the rest of this cycle's outbound leg.
            em.replay_abort_count += 1
            scout.em_log_events.append({
                "event": "EXPERIENCE_REPLAY_ABORT", "experience_id": em.active_experience_id,
                "target_index": target_index, "reason": "stuck_bounded_ticks",
            })
            em.abandon_replay()
            scout.em_target_lock = None
            scout.em_stuck_ticks = 0
            return None

        # Bounded local shortcut selection (fixed N, not tuned) -- only
        # attempted when not already mid-attempt/mid-recovery for the
        # current target (a fresh lock just started this tick).
        if scout.em_shortcut_target_index is None and scout.em_stuck_ticks == 0:
            window = em.lookahead_window()
            # Shortcut Fallback Correction: never immediately re-attempt a
            # (source_pointer, target_index) candidate that already aborted
            # during THIS replay episode -- falls through to the plain
            # pointer target below instead. Cleared every new episode
            # (start_cycle) and on abandonment; never a long-term or
            # cross-cycle blacklist, never touches confidence/Experience
            # records.
            if (
                window and window[-1] != em.active_route_pointer
                and (em.active_route_pointer, window[-1]) not in em.blocked_shortcut_pairs
            ):
                scout.em_shortcut_target_index = window[-1]
                # Mechanism Correctness Audit fix (Blocker 3): freeze the
                # attempt's own start position/pointer/odometer HERE, before
                # any shortcut-attempt motion occurs, so success-time
                # distance-saved computation compares against the Scout's
                # actual state at attempt start (not some later tick).
                scout.em_shortcut_start_x_m, scout.em_shortcut_start_y_m = cur_x, cur_y
                scout.em_shortcut_start_pointer = em.active_route_pointer
                scout.em_shortcut_travelled_m = 0.0
                em.shortcut_attempt_count += 1
                scout.em_log_events.append({
                    "event": "EXPERIENCE_SHORTCUT_ATTEMPT", "experience_id": em.active_experience_id,
                    "target_index": scout.em_shortcut_target_index,
                })
                target_index = scout.em_shortcut_target_index
                target = em.current_target(target_index)
                scout.em_target_lock = None
                scout.em_stuck_ticks = 0

        # Movement arbitration toward `target` -- deliberately the SAME
        # two-step shape (rotate-if-misaligned, else forward-if-clear) as
        # the WM-retrace branch of _return_command; ToF safety
        # (_forward_body_clearance_safe) is re-evaluated fresh every tick
        # regardless of whether `target` is the plain next waypoint or a
        # farther shortcut candidate -- choosing a farther target changes
        # only the desired heading, never how many safety checks run
        # (see INTER_CYCLE_HEADING_AUDIT.md Section G / amendment doc E-F).
        dx, dy = target[0] - cur_x, target[1] - cur_y
        desired_heading = math.atan2(dy, dx)
        heading_error = _wm_wrap(desired_heading - memory.heading_rad)
        if abs(heading_error) > math.radians(22.5):
            self._start_turn(scout, 1.0 if heading_error > 0.0 else -1.0, "EM_RETRACE_TURN_45")
            return self._continue_turn(scout)
        if self._forward_body_clearance_safe(snapshot, sensor):
            return self.linear_speed_mps, 0.0, "EM_RETRACE_FORWARD"
        # Blocked: this DEV-phase implementation uses the same generic local
        # escape C1 already has, rather than porting WM/Return's S4
        # committed-escape nuance to EM -- a documented simplification (see
        # the implementation report), not a silent omission.
        scout.blocked_count += 1
        return self._begin_clear_side_turn(scout, snapshot, "EM_OBSTACLE_ESCAPE_TURN_45")

    def _explore_command(self, scout: ScoutState, snapshot, reading, sensor) -> tuple[float, float, str]:
        if not getattr(self, 'development_recovery_guard', False) and scout.recovery_stage:
            return self._contact_recovery_command(scout, snapshot)
        if not getattr(self, 'development_recovery_guard', False) and scout.recovery_departure_steps:
            if snapshot.front_m > self.safe_front_m:
                scout.recovery_departure_steps -= 1
                return self.linear_speed_mps, 0.0, "CONTACT_RECOVERY_DEPART_FORWARD"
            scout.recovery_departure_steps = 0
        if scout.turn_remaining_rad and scout.escape_direction == 0.0:
            return self._continue_turn(scout)
        if reading.detected:
            scout.resource_found_count += 1
            scout.phase = "HARVEST"
            scout.harvest_resource_id = reading.endpoint_id
            scout.harvest_start_s = float(self.env.time)
            scout.harvest_elapsed_s = 0.0
            scout.harvest_episode_count += 1
            return 0.0, 0.0, "RESOURCE_LIGHT_DETECTED"
        # An obstacle escape is one bounded actuator maneuver. It takes
        # priority over light/random exploration until a fresh scan confirms
        # a safe forward direction, then its state is immediately discarded.
        if scout.escape_direction != 0.0:
            return self._obstacle_escape_command(scout, snapshot)
        # C3 only: attempt EM-guided outbound movement before falling back to
        # plain C2 light-field/random exploration. Gated so this branch is
        # unreachable (condition is False before scout.experience_memory is
        # even evaluated) for C1 and C2 -- their action/RNG sequence is
        # provably unaffected. See PERSISTENT_SE2_ODOMETRY_DESIGN.md.
        if self.experience_memory_enabled and scout.experience_memory is not None:
            em_result = self._em_guided_explore_command(scout, snapshot, sensor)
            if em_result is not None:
                return em_result
        # A SOLAR_TURN_45 primitive that just completed must not be
        # immediately followed by another solar-guidance arbitration: at a
        # position where LEFT/RIGHT solar intensity is nearly equal, a
        # completed turn can make the *other* side read strongest, and
        # re-arbitrating before any translation occurs recreates the exact
        # geometry that triggered the first turn -- an unbounded stationary
        # turn-only limit cycle (confirmed in
        # tests/SOLAR_TURN_EXPLORE_DEADLOCK_DIAGNOSIS.md: 17,177 consecutive
        # ticks, zero net translation). Requiring one committed,
        # safety-gated forward attempt first changes the Scout's position
        # before solar guidance is read again, which a same-position
        # re-arbitration can never do. This flag is current-actuator-tick
        # state only (see ScoutState.solar_turn_progress_pending) -- no
        # location, route, or cross-tick memory is stored.
        if scout.solar_turn_progress_pending:
            scout.solar_turn_progress_pending = False
            if self._forward_body_clearance_safe(snapshot, sensor):
                return self.linear_speed_mps, 0.0, "SOLAR_TURN_PROGRESS_FORWARD"
            # Not safe to commit forward this tick -- fall through to the
            # unmodified obstacle-safety branches below, exactly as if no
            # solar turn had just completed.
        elif reading.guidance_active and reading.strongest_direction != "CENTER":
            direction = 1.0 if reading.strongest_direction == "LEFT" else -1.0
            self._start_turn(scout, direction, "SOLAR_TURN_45")
            scout.solar_turn_progress_pending = True
            return self._continue_turn(scout)
        # The front pair alone cannot prevent two circular Scouts from
        # side-swiping while their headings cross.  The same live side
        # clearance already required for a safe 45-degree body turn is also
        # a local collision guard during Explore.  No Scout identity, route,
        # or previous encounter is retained.
        if min(snapshot.left_m, snapshot.right_m) < self.turn_side_clearance_m:
            scout.blocked_count += 1
            return self._begin_clear_side_turn(
                scout, snapshot, "OBSTACLE_ESCAPE_TURN_45"
            )
        if snapshot.front_m <= self.safe_front_m:
            scout.blocked_count += 1
            return self._obstacle_escape_command(scout, snapshot)
        if scout.rng.random() < 0.012:
            direction = 1.0 if scout.rng.random() < 0.5 else -1.0
            self._start_turn(scout, direction, "EXPLORE_TURN_45")
            return self._continue_turn(scout)
        if not self._forward_body_clearance_safe(snapshot, sensor):
            scout.blocked_count += 1
            return self._begin_clear_side_turn(
                scout, snapshot, "OBSTACLE_ESCAPE_TURN_45"
            )
        return self.linear_speed_mps, 0.0, "EXPLORE_FORWARD"

    def _retired_return_policy(self, scout: ScoutState, snapshot, sensor) -> tuple[float, float, str] | None:
        """Existing baseline's stateless home-vector policy, quantized to 45°.

        The fixed home pose is a common navigation infrastructure cue, not a
        remembered outbound route.  No previous branch, route, or trip result
        is consulted here.
        """
        # The exact-bearing implementation is deliberately unreachable in C1.
        return None
            # An outside-FOV home bearing is not an obstacle observation.  A
            # prior implementation treated it as one, entering bypass even in
            # open space and forcing a long departure away from the Nest.
            # Rotate one body-safe 45-degree primitive to bring the cue into
            # the forward sensor field; only an *observed*, unsafe home ray
            # may invoke obstacle bypass.
    def _return_command(self, scout: ScoutState, snapshot, sensor) -> tuple[float, float, str]:
        """Stateless local return movement; RSSI never steers this policy."""
        # Complete an already-issued actuator maneuver before reading a WM
        # waypoint.  Otherwise a new 45-degree request every tick overwrites
        # the remaining angle and creates a stationary rotation pathology.
        # These C1 safety branches retain their original priority.
        if not getattr(self, 'development_recovery_guard', False) and scout.recovery_stage:
            return self._contact_recovery_command(scout, snapshot)
        if scout.escape_direction != 0.0:
            return self._obstacle_escape_command(scout, snapshot)
        if scout.turn_remaining_rad:
            return self._continue_turn(scout)
        # C2's only navigation difference: retrace sparse waypoints generated
        # by this Scout's executed outbound odometry in *this* cycle.  The WM
        # object has no Nest/Resource/environment coordinates and no RNG.  If
        # it is empty or disabled, the C1 branch below is unchanged.
        memory = scout.working_memory
        if self.working_memory_enabled and memory is not None and memory.is_valid:
            if memory.pop_if_reached(scout.cycle_id):
                scout.wm_target_lock = None
                scout.wm_stuck_ticks = 0
                scout.return_obstacle_escape_active = False
                scout.return_obstacle_escape_attempts = 0
                return 0.0, 0.0, "WM_POP_RETRACE"
            # F4 correction: the final current-cycle breadcrumb (the local
            # origin) is a valid retrace target on its own.  The previous
            # `len(memory.entries) > 1` guard here caused C2 to silently
            # abandon WM guidance the instant only that last, still-valid
            # entry remained -- confirmed in
            # tests/C2_FAILED_RETURN_ROOT_CAUSE_ANALYSIS.md (Part K/F4) to
            # hand control to the untargeted C1 stateless fallback inside
            # the gap between the WM pop tolerance (0.28 m) and the Nest
            # delivery radius (0.12 m).  `pop_if_reached` above already
            # never removes this last entry (`len(self.entries) > 1` in
            # c2_working_memory.py), so continuing to steer toward it here
            # cannot make WM lose or invent a waypoint; it only lets the
            # existing final-approach retrace finish instead of stopping
            # one step early.
            target = memory.return_target(scout.cycle_id)
            if target is not None:
                # S4 correction: a committed local obstacle escape in
                # progress must run to completion (or exhaust its bounded
                # attempt budget) before WM heading is re-arbitrated. The
                # original defect: a single blocked-forward tick handed
                # control to the generic obstacle-escape branches below,
                # which could clear after as little as one
                # OBSTACLE_ESCAPE_FORWARD tick (~0.022 m) -- nowhere near
                # enough to leave a tight conflict pocket -- after which
                # WM immediately re-requested the *same* heading toward
                # the *same* target, recreating the identical blocked
                # geometry.  Confirmed directly in
                # tests/C2_S4_RETURN_LIMIT_CYCLE_DIAGNOSIS.md: DEV02
                # Scout1 stayed inside a 0.02-0.13 m pocket for 2076.7 s
                # this way. Requiring at least
                # self.return_obstacle_escape_min_translation_m of net
                # local displacement before resuming heading arbitration
                # means a same-position re-arbitration can no longer
                # occur. This is a PHYSICAL/body clearance quantity (the
                # robot's own radius), deliberately NOT
                # memory.spacing_m -- WM breadcrumb spacing is a storage
                # parameter, not a physical escape distance, and the two
                # must not be coupled (tests/C2_PRE_FREEZE_REVIEW.md, Test
                # FREEZE-1). Ticks spent here never reach the
                # wm_target_lock/wm_stuck_ticks block below, so they are
                # never counted as "WM attempted this target and made no
                # progress" -- a safety maneuver is not the same thing as
                # a failed WM guidance attempt.
                if scout.return_obstacle_escape_active:
                    escaped = math.hypot(
                        memory.x_m - scout.return_obstacle_escape_start_x_m,
                        memory.y_m - scout.return_obstacle_escape_start_y_m,
                    ) >= self.return_obstacle_escape_min_translation_m
                    if escaped or scout.return_obstacle_escape_attempts >= self.escape_turn_limit:
                        # Either genuinely clear of the conflict pocket, or
                        # the bounded retry budget is exhausted -- resume
                        # normal WM arbitration on the SAME target (never
                        # skipped here); if it is still genuinely
                        # unreachable, the existing, unmodified
                        # wm_stuck_ticks / skip_unreachable bound below is
                        # the only thing that may eventually move past it.
                        scout.return_obstacle_escape_active = False
                        scout.return_obstacle_escape_attempts = 0
                    else:
                        scout.return_obstacle_escape_attempts += 1
                        return self._begin_clear_side_turn(
                            scout, snapshot, "WM_OBSTACLE_ESCAPE_COMMITTED_45"
                        )
                # F3 correction: bounded current-cycle route reacquisition.
                # If the active target has not yielded at least one
                # breadcrumb-spacing (memory.spacing_m) of net local
                # progress within return_stationary_turn_limit ticks -- the
                # same pathology bound already used for the existing
                # stationary-turn deadlock report -- treat this target as
                # temporarily unreachable and fall back to the next-older
                # current-cycle breadcrumb.  This uses only this Scout's
                # own stored route and local odometry; it adds no map,
                # coordinate, or path beyond what WM already recorded.
                if scout.wm_target_lock != target:
                    scout.wm_target_lock = target
                    scout.wm_target_lock_x_m, scout.wm_target_lock_y_m = memory.x_m, memory.y_m
                    scout.wm_stuck_ticks = 0
                else:
                    progressed = math.hypot(
                        memory.x_m - scout.wm_target_lock_x_m,
                        memory.y_m - scout.wm_target_lock_y_m,
                    ) >= memory.spacing_m
                    if progressed:
                        scout.wm_target_lock_x_m, scout.wm_target_lock_y_m = memory.x_m, memory.y_m
                        scout.wm_stuck_ticks = 0
                    else:
                        scout.wm_stuck_ticks += 1
                if (
                    scout.wm_stuck_ticks >= self.return_stationary_turn_limit
                    and memory.skip_unreachable(scout.cycle_id)
                ):
                    scout.wm_route_reacquisition_count += 1
                    scout.wm_target_lock = None
                    scout.wm_stuck_ticks = 0
                    return 0.0, 0.0, "WM_ROUTE_REACQUIRE"
                dx, dy = target[0] - memory.x_m, target[1] - memory.y_m
                desired_heading = math.atan2(dy, dx)
                heading_error = _wm_wrap(desired_heading - memory.heading_rad)
                if abs(heading_error) > math.radians(22.5):
                    self._start_turn(scout, 1.0 if heading_error > 0.0 else -1.0,
                                     "WM_RETRACE_TURN_45")
                    return self._continue_turn(scout)
                if self._forward_body_clearance_safe(snapshot, sensor):
                    return self.linear_speed_mps, 0.0, "WM_RETRACE_FORWARD"
                # Forward toward the (already correctly-faced) WM target is
                # unsafe: enter the committed escape above instead of
                # falling through to the generic C1 branches below, so the
                # next tick's re-arbitration is gated on real displacement.
                scout.return_obstacle_escape_active = True
                scout.return_obstacle_escape_start_x_m = memory.x_m
                scout.return_obstacle_escape_start_y_m = memory.y_m
                scout.return_obstacle_escape_attempts = 1
                return self._begin_clear_side_turn(
                    scout, snapshot, "WM_OBSTACLE_ESCAPE_COMMITTED_45"
                )
        if snapshot.front_m <= self.safe_front_m:
            scout.blocked_count += 1
            return self._obstacle_escape_command(scout, snapshot)
        if min(snapshot.left_m, snapshot.right_m) < self.turn_side_clearance_m:
            return self._begin_clear_side_turn(
                scout, snapshot, "RETURN_LOCAL_SIDE_CLEARANCE_ESCAPE_45"
            )
        if scout.rng.random() < 0.012:
            direction = 1.0 if scout.rng.random() < 0.5 else -1.0
            self._start_turn(scout, direction, "RETURN_LOCAL_TURN_45")
            return self._continue_turn(scout)
        if not self._forward_body_clearance_safe(snapshot, sensor):
            scout.blocked_count += 1
            return self._begin_clear_side_turn(scout, snapshot, "RETURN_LOCAL_ESCAPE_45")
        return self.linear_speed_mps, 0.0, "RETURN_LOCAL_FORWARD"

    def _environment_nest_reached(self, pose: RobotPose) -> bool:
        """Environment-only Return arrival check.

        Uses the SAME canonical Home predicate as Boot confirmation
        (`_environment_home_confirmed` -- Test HOME-14): physical
        membership in the Home/Nest region AND RSSI confirmation. A Scout
        does not need to return to its own cycle-departure point, or to
        any other Scout's origin, or to the Nest centroid specifically --
        only to *some* point inside the configured Home/Nest region with a
        passing RSSI reading (Test HOME-9). Also used, via this same
        method, by `_depleted_scout_can_be_restored`.

        Historical note: this previously used a separate, much tighter
        `nest_delivery_radius_m` (0.12 m) and `return_home_signal_threshold`
        as a distinct "delivery point" rule. Per
        docs/COMMON_NEST_INITIALIZATION_DESIGN.md and
        tests/C2_CANONICAL_HOME_ARRIVAL_REPORT.md, that radius was audited
        and found to represent only a historical arrival-point
        approximation, not a real physical docking mechanism, so it is no
        longer used here (kept as an unused, clearly-historical attribute
        for backward compatibility only -- see `self.nest_delivery_radius_m`
        in `__init__`).
        """
        home_confirmed, _rssi, _physical_region_ok = self._environment_home_confirmed(pose)
        return home_confirmed

    def _home_confirmed_for_scout(self, scout_id: int) -> bool:
        """Environment composition; portable Home policy receives only evidence."""
        if getattr(self, "development_task_observation", False):
            from task_observation_sim import synthesize_scout_home
            return self._home_policy.evaluate(synthesize_scout_home(
                self.env, scout_id, self._nest_beacon, self.home_region_radius_m))
        return self._environment_nest_reached(self._pose(self.env, scout_id))

    def _environment_accounting(self):
        """Private environment owner; never returned in a controller packet."""
        if not hasattr(self, "_environment_accounting_owner"):
            from environment_accounting import EnvironmentAccounting
            self._environment_accounting_owner = EnvironmentAccounting(self)
        return self._environment_accounting_owner

    def _task_accounting_request(self, request):
        """Narrow transaction boundary, returning immutable acknowledgments."""
        return self._environment_accounting().task_request(request)

    def _synthesize_task_observation(self, sensor):
        """Private environment composition, never passed to navigation."""
        if getattr(self, "development_environment_accounting", False):
            return self._environment_accounting().observe(sensor.robot_id, sensor)
        from task_observation_sim import synthesize_task_observation
        return synthesize_task_observation(sensor, self.energy_sensor,
                                           self._nest_beacon, self.home_region_radius_m)

    def _transaction_command_for(
        self, scout: ScoutState, sensor: IRSimDirectionalRangeSensor,
    ) -> tuple[float, float, str, Any, Any]:
        from task_transaction import TaskTransactions, TaskAuthorizationRequest
        if not hasattr(self, '_task_transactions'):
            self._task_transactions = TaskTransactions(self)
        observation = self._synthesize_task_observation(sensor)
        proposal = self._task_transactions.propose(scout, observation)
        try:
            seam = getattr(self, '_development_task_authorization', None)
            authorization_request = TaskAuthorizationRequest(proposal.token, proposal.scout_id,
                proposal.generation, proposal.observation_sequence, proposal.command)
            allow = True if seam is None else seam(authorization_request)
            return self._task_transactions.resolve(proposal, scout, proposal.observation_sequence, allow=allow)
        except Exception:
            self._task_transactions.discard(proposal)
            raise

    def _recovery_runtime(self):
        if not hasattr(self, '_development_recovery_runtime'):
            from recovery_runtime_sim import DevelopmentRecoveryRuntime
            self._development_recovery_runtime = DevelopmentRecoveryRuntime(self)
        return self._development_recovery_runtime

    def _command_for(
        self, scout: ScoutState, sensor: IRSimDirectionalRangeSensor,
    ) -> tuple[float, float, str, Any, Any]:
        if (getattr(self, 'development_recovery_guard', False)
                and getattr(self, 'development_task_transactions', False)):
            runtime = self._recovery_runtime()
            return runtime.resolve_batch([runtime.prepare(scout, sensor)])[0]
        if getattr(self, "development_task_transactions", False):
            return self._transaction_command_for(scout, sensor)
        development = getattr(self, "development_task_observation", False)
        if development:
            from task_observation_boundary import accept_task_observation
            from task_observation_types import LocalTaskRanges, LocalTaskLight
            observation = self._synthesize_task_observation(sensor)
            accepted = accept_task_observation(observation, now_s=float(self.env.time),
                                                threshold_dbm=self.home_signal_threshold)
            if not accepted.usable:
                # No task mutation and no fallback to pose/backend observations.
                empty = LocalTaskRanges(0., 0., 0., False, False, False, ())
                light = LocalTaskLight(False, None, False, "NONE", 0.)
                return 0., 0., "TASK_OBSERVATION_UNAVAILABLE", light, empty
            snapshot, reading, sensor = observation.ranges, observation.light, observation.ranges
        else:
            snapshot = sensor.read()
            reading = self.energy_sensor.read(snapshot.pose, sensor)
        if scout.phase == "EXPLORE":
            linear, angular, action = self._explore_command(scout, snapshot, reading, sensor)
        elif scout.phase == "HARVEST":
            # The endpoint identity is environment/logger data only. The
            # controller neither ranks nor navigates by rate or position.
            if getattr(self, "development_environment_accounting", False):
                from accounting_types import AccountingRequest
                ack = self._task_accounting_request(AccountingRequest(
                    scout.scout_id, "HARVEST", scout.harvest_resource_id))
                if not ack.applied:
                    linear, angular, action = 0.0, 0.0, "HARVEST_PAUSED"
                elif ack.complete:
                    scout.collection_count += 1
                    scout.return_attempt_count += 1
                    scout.collected_at_s = ack.time_s
                    scout.phase = "RETURN_HOME"
                    linear, angular, action = 0.0, 0.0, "HARVEST_COMPLETE"
                else:
                    linear, angular, action = 0.0, 0.0, "HARVEST_ACTIVE"
            else:
                endpoint = next((item for item in self.energy_sensor.endpoints
                                 if item.endpoint_id == scout.harvest_resource_id), None)
                if endpoint is None or not reading.detected or reading.endpoint_id != endpoint.endpoint_id:
                    linear, angular, action = 0.0, 0.0, "HARVEST_PAUSED"
                else:
                    increment = endpoint.relative_harvest_rate * self.env.step_time
                    scout.carried_harvest_energy = min(
                        self.harvest_payload_target, scout.carried_harvest_energy + increment
                    )
                    scout.total_harvested_energy += increment
                    scout.harvest_elapsed_s += self.env.step_time
                    if scout.carried_harvest_energy >= self.harvest_payload_target - 1e-12:
                        scout.collection_count += 1
                        scout.return_attempt_count += 1
                        scout.collected_at_s = float(self.env.time)
                        scout.phase = "RETURN_HOME"
                        linear, angular, action = 0.0, 0.0, "HARVEST_COMPLETE"
                    else:
                        linear, angular, action = 0.0, 0.0, "HARVEST_ACTIVE"
        elif scout.phase == "RETURN_HOME":
            if (accepted.home_confirmed if development else self._environment_nest_reached(snapshot.pose)):
                scout.phase = "DELIVER"
                linear, angular, action = 0.0, 0.0, "NEST_REACHED"
            else:
                linear, angular, action = self._return_command(scout, snapshot, sensor)
        elif scout.phase == "DELIVER":
            scout.delivery_count += 1
            scout.completed_cycle_count += 1
            scout.trip_rows.append({
                "trip_id": scout.trip_id, "cycle_id": scout.cycle_id, "outcome": "SUCCESS", "collection_s": scout.collected_at_s,
                "delivery_s": float(self.env.time), "trip_distance_m": scout.trip_distance_m,
            })
            scout.trip_distance_m = 0.0
            scout.collected_at_s = None
            if getattr(self, "development_environment_accounting", False):
                from accounting_types import AccountingRequest
                delivery_ack = self._task_accounting_request(AccountingRequest(scout.scout_id, "RELEASE_PAYLOAD"))
            else:
                scout.last_delivered_energy = scout.carried_harvest_energy
                scout.delivered_harvest_energy += scout.last_delivered_energy
                scout.carried_harvest_energy = 0.0
            scout.harvest_resource_id = None
            scout.harvest_start_s = None
            scout.phase = (
                "COMPLETE"
                if (delivery_ack.trip_complete if getattr(self, "development_environment_accounting", False)
                    else self.mission_mode == "trip_limited" and scout.trip_id >= self.trip_count)
                else "EXPLORE"
            )
            scout.trip_id += 1
            if scout.phase == "EXPLORE":
                scout.started_trip_count += 1
                scout.cycle_id += 1
            linear, angular, action = 0.0, 0.0, "DELIVER"
        else:
            linear, angular, action = 0.0, 0.0, "MISSION_COMPLETE"
        # Reuse this exact current sensor frame for passive trajectory
        # logging.  The previous second read occurred at the same simulated
        # instant and did not affect control; removing it reduces wall-clock
        # overhead without skipping any controller/sensor timestep.
        return linear, angular, action, reading, snapshot

    @staticmethod
    def _behavioral_outcome(scout: ScoutState) -> str:
        if scout.phase == "RETURN_HOME":
            return "TIME_LIMIT_REACHED"
        if scout.delivery_count:
            return "SUCCESS" if scout.phase == "COMPLETE" else "TIME_LIMIT_REACHED"
        if scout.return_attempt_count:
            return "RETURN_FAILED"
        if scout.resource_found_count:
            return "NO_SUCCESSFUL_DELIVERY"
        return "RESOURCE_NOT_FOUND"

    def _depleted_scout_can_be_restored(self, scout: ScoutState) -> bool:
        """Whether the currently physical C1 Nest mechanism can revive Scout.

        This is a termination predicate, not a controller/navigation input.
        A zero-energy body at the Nest is not stranded while common Nest
        Energy can still perform the fixed maintenance recharge.
        """
        if getattr(self, "development_environment_accounting", False):
            return self._environment_accounting().can_restore(scout.scout_id)
        return (
            scout.phase == "DEPLETED"
            and self.nest_energy > 1e-12
            and self._home_confirmed_for_scout(scout.scout_id)
        )

    def _nest_target_reached(self) -> bool:
        """Numerically stable research-target comparison."""
        if getattr(self, "development_environment_accounting", False):
            return self._environment_accounting().target_reached()
        return self.nest_energy + 1e-12 >= float(self.nest_energy_target)

    def _colony_failure_all_depleted(self) -> bool:
        """True only when no Scout has any valid future energy-changing action."""
        if getattr(self, "development_environment_accounting", False):
            return self._environment_accounting().all_depleted()
        for scout in self.scouts:
            if scout.phase not in {"DEPLETED", "COMPLETE"}:
                # An active Scout can still explore, return with payload, or
                # deliver; another Scout at zero energy does not end Colony.
                return False
            if self._depleted_scout_can_be_restored(scout):
                return False
        return True

    def _termination_state_snapshot(
        self,
        last_meaningful_event_time_s: float,
        last_active_scout_id: int | None,
    ) -> dict[str, Any]:
        return {
            "nest_energy": self.nest_energy,
            "last_meaningful_event_time_s": last_meaningful_event_time_s,
            "last_active_scout_id": last_active_scout_id,
            "scouts": [{
                "scout_id": scout.scout_id, "phase": scout.phase,
                "internal_energy": scout.internal_energy,
                "carried_payload": scout.carried_harvest_energy,
                "last_active": scout.phase not in {"DEPLETED", "COMPLETE"},
            } for scout in self.scouts],
        }

    def run(self) -> dict[str, Any]:
        trajectory = (self.run_dir / "swarm_trajectory.csv").open("w", newline="", encoding="utf-8")
        event_file = (self.run_dir / "swarm_events.csv").open("w", newline="", encoding="utf-8")
        trip_file = (self.run_dir / "swarm_trip_summary.csv").open("w", newline="", encoding="utf-8")
        energy_timeline_file = (self.run_dir / "nest_energy_timeline.csv").open(
            "w", newline="", encoding="utf-8"
        )
        robot_energy_file = (self.run_dir / "robot_energy_timeline.csv").open("w", newline="", encoding="utf-8")
        transition_file = (self.run_dir / "state_transitions.csv").open("w", newline="", encoding="utf-8")
        wm_file = (self.run_dir / "working_memory_events.csv").open("w", newline="", encoding="utf-8")
        em_file = (self.run_dir / "experience_memory_events.csv").open("w", newline="", encoding="utf-8")
        trajectory_writer = csv.DictWriter(trajectory, fieldnames=[
            "sim_time_s", "scout_id", "trip_id", "cycle_id", "phase", "x_m", "y_m", "heading_deg", "action",
            "linear_velocity_mps", "angular_velocity_radps", "front_m", "left_m", "right_m", "solar_max",
            "cumulative_distance_m", "trip_distance_m", "diagonal_turn_count",
        ])
        event_writer = csv.DictWriter(event_file, fieldnames=["sim_time_s", "scout_id", "trip_id", "event", "detail"])
        trip_writer = csv.DictWriter(trip_file, fieldnames=["scout_id", "trip_id", "cycle_id", "outcome", "collection_s", "delivery_s", "trip_distance_m"])
        energy_timeline_writer = csv.DictWriter(
            energy_timeline_file,
            fieldnames=[
                "run_id", "seed", "timestamp", "scout_id", "event_type",
                "previous_energy", "delivered_energy", "withdrawal_energy",
                "new_energy", "gross_delivered_energy", "target",
            ],
        )
        robot_energy_writer = csv.DictWriter(robot_energy_file, fieldnames=["sim_time_s", "scout_id", "trip_id", "cycle_id", "phase", "internal_energy", "energy_before", "energy_after", "energy_consumed", "event"])
        transition_writer = csv.DictWriter(transition_file, fieldnames=["sim_time_s", "seed", "scout_id", "trip_id", "cycle_id", "previous_state", "new_state", "reason"])
        wm_writer = csv.DictWriter(wm_file, fieldnames=["sim_time_s", "seed", "scout_id", "cycle_id", "operation", "wm_size", "detail"])
        em_writer = csv.DictWriter(em_file, fieldnames=[
            "sim_time_s", "seed", "scout_id", "cycle_id", "event", "experience_id", "local_resource_tag",
            "source_cycle_id", "old_route_length_m", "candidate_route_length_m", "new_route_length_m",
            "distance_saved_m", "route_length_m", "energy_cost", "resource_score",
            "confidence_before", "confidence_after", "target_index", "reason", "detail",
            # Mechanism Correctness Audit fix (Blocker 3): shortcut
            # navigation-success vs actual-distance-improvement. Populated
            # only on EXPERIENCE_SHORTCUT_IMPROVED_ROUTE/
            # EXPERIENCE_SHORTCUT_NO_IMPROVEMENT rows.
            "original_segment_distance_m", "actual_shortcut_distance_m", "shortcut_distance_saved_m",
        ])
        trajectory_writer.writeheader(); event_writer.writeheader(); trip_writer.writeheader(); energy_timeline_writer.writeheader(); robot_energy_writer.writeheader(); transition_writer.writeheader(); wm_writer.writeheader(); em_writer.writeheader()

        def _log_em_events(scout_id: int, cycle_id: int, events: list[dict]) -> None:
            for ev in events:
                row = {
                    "sim_time_s": round(float(self.env.time), 6), "seed": self.seed,
                    "scout_id": scout_id, "cycle_id": cycle_id,
                }
                row.update(ev)
                row["event"] = ev.get("event", "")
                em_writer.writerow(row)
        coverage: dict[int, set[tuple[int, int]]] = {i: set() for i in range(self.scout_count)}
        for scout in self.scouts:
            scout.previous_pose = self._pose(self.env, scout.scout_id)
            scout.trip_start_s = 0.0
            # Boot/Home confirmation (common infrastructure -- identical for
            # C1 and C2).  A Scout's spawn position must never silently
            # become its Home origin: it must first pass a physical
            # Home-region containment check AND an RSSI Home-confirmation
            # threshold, in that order, before anything cycle-local (WM
            # included) is initialized.  See
            # docs/COMMON_NEST_INITIALIZATION_DESIGN.md.
            event_writer.writerow({"sim_time_s": 0.0, "scout_id": scout.scout_id, "trip_id": 1,
                                   "event": "SCOUT_BOOT", "detail": "boot_home_confirmation_pending"})
            if getattr(self, "development_task_observation", False):
                from task_observation_sim import synthesize_scout_home
                home = synthesize_scout_home(self.env, scout.scout_id, self._nest_beacon,
                                            self.home_region_radius_m)
                home_confirmed = self._home_policy.evaluate(home)
                rssi_scalar, physical_region_ok = home.rssi_dbm, home.nest_presence
            else:
                home_confirmed, rssi_scalar, physical_region_ok = self._environment_home_confirmed(scout.previous_pose)
            event_writer.writerow({"sim_time_s": 0.0, "scout_id": scout.scout_id, "trip_id": 1,
                                   "event": "HOME_RSSI_SAMPLE",
                                   "detail": f"rssi={rssi_scalar:.6f}; threshold={self.home_signal_threshold:.6f}"})
            event_writer.writerow({"sim_time_s": 0.0, "scout_id": scout.scout_id, "trip_id": 1,
                                   "event": "HOME_PHYSICAL_REGION_CHECK",
                                   "detail": f"inside_home_region={physical_region_ok}; home_region_radius_m={self.home_region_radius_m:.6f}"})
            if not home_confirmed:
                # Fail fast and clearly.  A Scout that does not start inside
                # the configured Home region, or that fails RSSI
                # confirmation there, must never have its spawn point
                # silently accepted as Home -- that would record a false
                # Home origin for the whole experiment.
                for _f in (trajectory_file, event_file, trip_file, energy_timeline_file,
                           robot_energy_file, transition_file, wm_file):
                    _f.flush()
                raise RuntimeError(
                    "INVALID_INITIAL_HOME_STATE: "
                    f"scout_id={scout.scout_id} home_confirmed=False "
                    f"physical_region_ok={physical_region_ok} rssi={rssi_scalar:.6f} "
                    f"home_signal_threshold={self.home_signal_threshold:.6f} "
                    f"home_region_radius_m={self.home_region_radius_m:.6f}"
                )
            scout.boot_home_confirmed = True
            event_writer.writerow({"sim_time_s": 0.0, "scout_id": scout.scout_id, "trip_id": 1,
                                   "event": "HOME_CONFIRMED",
                                   "detail": f"scout_id={scout.scout_id}; rssi={rssi_scalar:.6f}; "
                                             f"threshold={self.home_signal_threshold:.6f}; "
                                             f"physical_region_ok={physical_region_ok}; "
                                             f"cycle_id={scout.cycle_id}"})
            if self.working_memory_enabled and scout.working_memory is not None:
                if getattr(self, "development_wm_local_motion", False):
                    scout.working_memory.start_cycle(scout.cycle_id, home_qualified=True)
                else:
                    scout.working_memory.start_cycle(scout.cycle_id)
                scout.wm_last_logged_target_size = None
                wm_writer.writerow({"sim_time_s": 0.0, "seed": self.seed, "scout_id": scout.scout_id, "cycle_id": scout.cycle_id, "operation": "WM_RESET", "wm_size": scout.working_memory.size, "detail": "cycle_start_local_origin"})
            if self.experience_memory_enabled and scout.experience_memory is not None:
                scout.em_cycle_start_internal_energy = scout.internal_energy
                scout.em_target_lock = None; scout.em_stuck_ticks = 0; scout.em_shortcut_target_index = None
                selection = scout.experience_memory.start_cycle(
                    scout.cycle_id, _EMPose(scout.em_odom_x_m, scout.em_odom_y_m, scout.em_odom_heading_rad),
                )
                if selection.get("selected"):
                    _log_em_events(scout.scout_id, scout.cycle_id, [{
                        "event": "EXPERIENCE_SELECTED", "experience_id": selection["experience_id"],
                        "local_resource_tag": selection["local_resource_tag"],
                        "confidence_before": selection["confidence"], "resource_score": selection["resource_score"],
                        "reason": selection["reason"],
                    }])
            event_writer.writerow({"sim_time_s": 0.0, "scout_id": scout.scout_id, "trip_id": 1,
                                   "event": "SCOUT_START", "detail": "independent local-reactive baseline"})
            robot_energy_writer.writerow({"sim_time_s": 0.0, "scout_id": scout.scout_id,
                                         "trip_id": scout.trip_id, "cycle_id": scout.cycle_id, "internal_energy": scout.internal_energy, "energy_before": scout.internal_energy, "energy_after": scout.internal_energy, "energy_consumed": 0.0, "event": "INITIAL", "phase": scout.phase})

        maximum_steps = (self._environment_accounting().maximum_steps()
                         if getattr(self, "development_environment_accounting", False)
                         else int(math.ceil(self.duration_s / self.env.step_time)))
        mission_complete = False
        target_reached_time_s: float | None = None
        termination_time_s: float | None = None
        last_meaningful_event_time_s = 0.0
        last_active_scout_id: int | None = None
        termination_reason = "TIME_LIMIT_REACHED"
        for step in range(maximum_steps):
            # The completed colony target is absorbing and has priority over
            # recovery/depletion handling in the same state.
            if self.mission_mode == "research" and self._nest_target_reached():
                mission_complete = True
                target_reached_time_s = round(float(self.env.time), 6)
                termination_time_s = target_reached_time_s
                termination_reason = "NEST_ENERGY_TARGET_REACHED"
                event_writer.writerow({"sim_time_s": target_reached_time_s, "scout_id": "COLONY",
                                       "trip_id": "", "event": "MISSION_COMPLETE",
                                       "detail": f"nest_energy={self.nest_energy:.6f}; target={self.nest_energy_target}; termination_reason=NEST_ENERGY_TARGET_REACHED"})
                break
            for scout in self.scouts:
                if getattr(self, "development_environment_accounting", False):
                    self._environment_accounting().mandatory_depletion(scout.scout_id)
                    continue
                if (
                    scout.internal_energy <= 1e-12
                    and scout.phase not in {"COMPLETE", "CONTACT_STALLED", "DEPLETED", "DELIVER"}
                    and not (
                        scout.phase == "RETURN_HOME"
                        and scout.carried_harvest_energy > 0.0
                        and self._home_confirmed_for_scout(scout.scout_id)
                    )
                ):
                    scout.depleted = True
                    scout.phase = "DEPLETED"
            # A depleted Scout exactly inside the physical Nest region may be
            # restored by the fixed common recharge mechanism.  This is not a
            # strategic decision and prevents a false ALL_DEPLETED outcome.
            for scout in self.scouts:
                if not self._depleted_scout_can_be_restored(scout):
                    continue
                if getattr(self, "development_environment_accounting", False):
                    ack = self._environment_accounting().withdraw(scout.scout_id, restoration=True)
                    before, withdrawal = ack.before, ack.amount
                    if withdrawal <= 0.0:
                        continue
                else:
                    withdrawal = min(
                        self.internal_energy_capacity - scout.internal_energy,
                        self.nest_energy,
                    )
                    if withdrawal <= 0.0:
                        continue
                    before = self.nest_energy
                    self.nest_energy -= withdrawal
                    self.total_nest_withdrawal += withdrawal
                    scout.internal_energy += withdrawal
                    scout.nest_withdrawn_energy += withdrawal
                    scout.depleted = False
                    scout.phase = "EXPLORE"
                now = round(float(self.env.time), 6)
                event_writer.writerow({"sim_time_s": now, "scout_id": scout.scout_id,
                                       "trip_id": scout.trip_id, "event": "NEST_ENERGY_WITHDRAWAL",
                                       "detail": f"withdrawal={withdrawal:.6f}; net_nest_energy={self.nest_energy:.6f}; robot_energy={scout.internal_energy:.6f}; restored_from_depleted=true"})
                energy_timeline_writer.writerow({
                    "run_id": self.run_dir.name, "seed": self.seed, "timestamp": now,
                    "scout_id": scout.scout_id, "event_type": "ROBOT_RECHARGE_WITHDRAWAL",
                    "previous_energy": before, "delivered_energy": 0.0,
                    "withdrawal_energy": withdrawal, "new_energy": self.nest_energy,
                    "gross_delivered_energy": self.gross_delivered_energy,
                    "target": self.nest_energy_target,
                })
                last_meaningful_event_time_s = now
            commands, rows = [], []
            previous_phases = {s.scout_id: s.phase for s in self.scouts}
            recovery_results = (self._recovery_runtime().command_batch()
                                if getattr(self, 'development_recovery_guard', False) else None)
            for scout, sensor in zip(self.scouts, self.sensors, strict=True):
                previous_phase = previous_phases[scout.scout_id]
                if recovery_results is None:
                    linear, angular, action, reading, snapshot = self._command_for(scout, sensor)
                else:
                    linear, angular, action, reading, snapshot = recovery_results[scout.scout_id]
                commands.append([linear, angular])
                rows.append((
                    scout, snapshot, reading, action, linear, angular, previous_phase,
                    scout.recovery_stage,
                ))
                if scout.phase not in {"DEPLETED", "COMPLETE"}:
                    last_active_scout_id = scout.scout_id
            if getattr(self, 'development_wm_local_motion', False):
                if not hasattr(self, '_wm_motion_runtime'):
                    from wm_motion_sim import WorkingMemoryMotionComposer
                    self._wm_motion_runtime = WorkingMemoryMotionComposer(self)
                self._wm_motion_runtime.bind_batch()
            action_ids = [self.env.objects.index(self.env.robot_list[i]) for i in range(self.scout_count)]
            if recovery_results is not None:
                self._recovery_runtime().before_physics()
            self.env.step(commands, action_id=action_ids)
            if getattr(self, "development_wm_local_motion", False):
                self._wm_motion_runtime.close_batch()
            for scout, snapshot, reading, action, linear, angular, previous_phase, recovery_stage in rows:
                contact_stall_started = False
                pose = self._pose(self.env, scout.scout_id)
                moved = math.hypot(pose.x_m - scout.previous_pose.x_m, pose.y_m - scout.previous_pose.y_m)
                turned = abs(_wrap(pose.theta_rad - scout.previous_pose.theta_rad)) > 1e-7
                # Mechanism Correctness Audit fix (Blocker 3): accumulate
                # actual travelled distance for the shortcut attempt this
                # tick's motion was commanded under (em_shortcut_target_index
                # reflects the state _command_for just left the Scout in,
                # covering both the attempt-start tick and every subsequent
                # in-flight tick; the arrival/abort-detection tick itself
                # commands zero motion, so nothing is missed or double-
                # counted -- see docs/C3_EXPERIENCE_MEMORY_MECHANISM_AUDIT.md
                # Section D).
                if action != 'TASK_VETO' and self.experience_memory_enabled and scout.em_shortcut_target_index is not None:
                    scout.em_shortcut_travelled_m += moved
                # Wheel-path proxy from the executed differential command:
                # linear path plus in-place wheel travel. This is common
                # energy physics and never feeds a strategic C1 decision.
                if getattr(self, "development_environment_accounting", False):
                    energy_ack = self._environment_accounting().charge(scout.scout_id, moved,
                        _wrap(pose.theta_rad - scout.previous_pose.theta_rad))
                    energy_before, energy_consumed = energy_ack.before, energy_ack.consumed
                    robot_depleted_started = energy_ack.depleted_started
                else:
                    wheel_path_delta = moved + 0.07 * abs(_wrap(pose.theta_rad - scout.previous_pose.theta_rad))
                    energy_before = scout.internal_energy
                    energy_consumed = self.energy_cost_per_encoder_distance * wheel_path_delta
                    scout.internal_energy = max(0.0, energy_before - energy_consumed)
                    scout.minimum_internal_energy = min(scout.minimum_internal_energy, scout.internal_energy)
                    robot_depleted_started = False
                    if scout.internal_energy <= 1e-12 and scout.phase not in {"COMPLETE", "CONTACT_STALLED", "DEPLETED", "DELIVER"}:
                        scout.depleted = True
                        scout.phase = "DEPLETED"
                        robot_depleted_started = True
                commanded_motion = abs(linear) > 1e-9 or abs(angular) > 1e-9
                if action != 'TASK_VETO' and not getattr(self, 'development_recovery_guard', False):
                    if recovery_stage:
                        scout.recovery_translation_m += moved
                        scout.recovery_rotation_rad += abs(
                            _wrap(pose.theta_rad - scout.previous_pose.theta_rad)
                        )
                    if action == "CONTACT_RECOVERY_VERIFY":
                        if self._recovery_physically_succeeded(scout):
                            scout.recovery_stage = ""
                            scout.contact_stall_steps = 0
                            scout.recovery_departure_steps = self.bypass_departure_step_count
                            # The recovery back-off itself has travelled the
                            # body-safe clearance.  It has therefore left the
                            # original contact geometry; a later physical contact
                            # is a genuinely new bounded safety episode.
                            if scout.recovery_translation_m >= self.safe_front_m:
                                scout.contact_recovery_episode_count = 0
                            action = "CONTACT_RECOVERY_COMPLETE"
                        elif scout.contact_recovery_episode_count < 2:
                            # The first bounded maneuver made real motion but a
                            # current collision remains (for example at a wall
                            # corner while another physical Scout is nearby).
                            # This is not yet a stalled actuator.  Take exactly
                            # one further fresh-sensor recovery maneuver before
                            # classifying the run as an engineering failure.
                            # The counter is current contact-actuator state only;
                            # it is cleared after a proven departure and never
                            # records a place, peer identity, or route.
                            scout.contact_recovery_episode_count += 1
                            scout.contact_recovery_count += 1
                            scout.recovery_stage = "BACK_OFF"
                            scout.recovery_steps_remaining = self.bypass_departure_step_count
                            scout.recovery_translation_m = 0.0
                            scout.recovery_rotation_rad = 0.0
                            action = "CONTACT_RECOVERY_RETRY"
                        else:
                            # This recovery episode itself failed to move the body
                            # or rotate it out of contact.  That is a genuine
                            # controller/physics failure, unlike a later and
                            # separate contact after a proven departure.
                            scout.recovery_stage = ""
                            robot = self.env.robot_list[scout.scout_id]
                            scout.recovery_failure_detail = (
                                "translation_m="
                                f"{scout.recovery_translation_m:.6f}; "
                                "rotation_rad="
                                f"{scout.recovery_rotation_rad:.6f}; "
                                f"collision={bool(robot.collision)}; "
                                f"stop_flag={bool(robot.stop_flag)}"
                            )
                            scout.contact_stalled = True
                            scout.phase = "CONTACT_STALLED"
                            contact_stall_started = True
                self._record_physical_stationary_rotation(
                    scout, moved_m=moved, turned=turned,
                    angular_velocity_radps=angular,
                )
                if action != 'TASK_VETO' and not getattr(self, 'development_recovery_guard', False):
                    if (
                        commanded_motion and moved < 1e-7 and not turned
                        and not scout.recovery_stage
                    ):
                        scout.contact_stall_steps += 1
                    else:
                        scout.contact_stall_steps = 0
                    if (
                        scout.contact_stall_steps >= 3
                        and scout.phase not in {"COMPLETE", "CONTACT_STALLED"}
                    ):
                        if scout.contact_recovery_episode_count < 2:
                            scout.contact_recovery_episode_count += 1
                            scout.contact_recovery_count += 1
                            scout.contact_stall_steps = 0
                            scout.recovery_stage = "BACK_OFF"
                            # Retreat by the already defined body-safe clearance
                            # before reorienting.  Eight 0.1 s ticks (0.176 m)
                            # could leave the circular body inside the same corner
                            # even when all three directional beams looked clear.
                            scout.recovery_steps_remaining = self.bypass_departure_step_count
                            scout.recovery_translation_m = 0.0
                            scout.recovery_rotation_rad = 0.0
                            action = "CONTACT_RECOVERY_START"
                        else:
                            scout.contact_stalled = True
                            scout.phase = "CONTACT_STALLED"
                            contact_stall_started = True
                scout.distance_m += moved
                if action != 'TASK_VETO':
                    scout.trip_distance_m += moved
                heading_delta = _wrap(pose.theta_rad - scout.previous_pose.theta_rad)
                wm_operation = None
                if getattr(self, 'development_wm_local_motion', False):
                    wm_operation = self._wm_motion_runtime.consume(scout)
                elif (
                    action != 'TASK_VETO' and self.working_memory_enabled and scout.working_memory is not None
                    and scout.phase in {"EXPLORE", "HARVEST", "RETURN_HOME"}
                ):
                    wm_operation = scout.working_memory.update_executed_motion(
                        moved_m=moved, heading_delta_rad=heading_delta,
                        cycle_id=scout.cycle_id,
                        record_breadcrumb=scout.phase in {"EXPLORE", "HARVEST"},
                    )
                # C3 only: persistent, NEVER-cycle-reset EM odometry accumulator.
                # Consumes the exact same moved/heading_delta scalars already
                # computed above for WM -- no new sensor read, no simulator
                # ground-truth pose access from this point on. See
                # PERSISTENT_SE2_ODOMETRY_DESIGN.md Sections A-C.
                if action != 'TASK_VETO' and self.experience_memory_enabled:
                    scout.em_odom_heading_rad = _wm_wrap(scout.em_odom_heading_rad + heading_delta)
                    scout.em_odom_x_m += moved * math.cos(scout.em_odom_heading_rad)
                    scout.em_odom_y_m += moved * math.sin(scout.em_odom_heading_rad)
                scout.previous_pose = pose
                # Passive research metric only.  Restore the historical
                # maze-scale 0.50 m reporting bin; this never feeds control.
                coverage[scout.scout_id].add((math.floor(pose.x_m / 0.5), math.floor(pose.y_m / 0.5)))
                trajectory_writer.writerow({
                    "sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                    "trip_id": (scout.trip_id if self.mission_mode == "research" else min(scout.trip_id, self.trip_count)),
                    "cycle_id": scout.cycle_id, "phase": scout.phase,
                    "x_m": pose.x_m, "y_m": pose.y_m, "heading_deg": math.degrees(pose.theta_rad),
                    "action": action, "linear_velocity_mps": linear, "angular_velocity_radps": angular,
                    "front_m": snapshot.front_m, "left_m": snapshot.left_m, "right_m": snapshot.right_m,
                    "solar_max": reading.solar_max, "cumulative_distance_m": scout.distance_m,
                    "trip_distance_m": scout.trip_distance_m, "diagonal_turn_count": scout.diagonal_turn_count,
                })
                robot_energy_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                             "trip_id": scout.trip_id, "cycle_id": scout.cycle_id, "internal_energy": scout.internal_energy, "energy_before": energy_before, "energy_after": scout.internal_energy, "energy_consumed": energy_consumed, "event": "MOTION", "phase": scout.phase})
                if previous_phase != scout.phase:
                    transition_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "seed": self.seed,
                                                "scout_id": scout.scout_id, "trip_id": scout.trip_id,
                                                "cycle_id": scout.cycle_id, "previous_state": previous_phase,
                                                "new_state": scout.phase, "reason": action})
                if self.working_memory_enabled and scout.working_memory is not None:
                    memory = scout.working_memory
                    if wm_operation is not None:
                        wm_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "seed": self.seed, "scout_id": scout.scout_id, "cycle_id": scout.cycle_id, "operation": wm_operation, "wm_size": memory.size, "detail": "executed_outbound_odometry"})
                    # A read is meaningful for analysis only when the active
                    # retrace target changes (the stack size changes).  Do not
                    # write a duplicate row for every control tick.
                    if action in {"WM_POP_RETRACE", "WM_RETRACE_FORWARD", "WM_RETRACE_TURN_45", "WM_ROUTE_REACQUIRE"} and scout.wm_last_logged_target_size != memory.size:
                        operation = "WM_POP" if action == "WM_POP_RETRACE" else ("WM_ROUTE_REACQUIRE" if action == "WM_ROUTE_REACQUIRE" else "WM_READ")
                        wm_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "seed": self.seed, "scout_id": scout.scout_id, "cycle_id": scout.cycle_id, "operation": operation, "wm_size": memory.size, "detail": action})
                        scout.wm_last_logged_target_size = memory.size
                if action == "RESOURCE_DETECTED":
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "RESOURCE_DETECTED",
                                           "detail": self.energy_sensor.active_endpoint.endpoint_id})
                elif action == "RESOURCE_LIGHT_DETECTED":
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "RESOURCE_LIGHT_DETECTED",
                                           "detail": scout.harvest_resource_id or "UNKNOWN"})
                elif action == "HARVEST_ACTIVE":
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "HARVEST_ACTIVE",
                                           "detail": f"resource_id={scout.harvest_resource_id}; carried_energy={scout.carried_harvest_energy:.6f}"})
                elif action == "HARVEST_COMPLETE":
                    # C3 only: capture the near-field-observed resource tag
                    # NOW, before _command_for's own DELIVER handling clears
                    # scout.harvest_resource_id back to None. This is the
                    # SAME tag already logged here for C1/C2 -- no new read.
                    if self.experience_memory_enabled:
                        scout.em_pending_resource_tag = scout.harvest_resource_id
                        # Mechanism Correctness Audit fix (Blocker 1): freeze
                        # the outbound route HERE. This event fires on the
                        # same tick _command_for set scout.phase =
                        # "RETURN_HOME" (see the HARVEST branch above) --
                        # strictly before any RETURN_HOME tick has had a
                        # chance to run _return_command and pop WM entries.
                        # scout.working_memory.entries is therefore still the
                        # full, untouched outbound breadcrumb stack. Copied
                        # as plain (x_m, y_m) tuples -- the live WMEntry
                        # objects/list are never referenced afterward.
                        if scout.working_memory is not None and scout.working_memory.is_valid:
                            scout.em_frozen_outbound_route = [
                                (e.x_m, e.y_m) for e in scout.working_memory.entries
                            ]
                        else:
                            scout.em_frozen_outbound_route = None
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "HARVEST_COMPLETE",
                                           "detail": f"resource_id={scout.harvest_resource_id}; carried_energy={scout.carried_harvest_energy:.6f}; harvest_elapsed_s={scout.harvest_elapsed_s:.6f}"})
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "RETURN_HOME_START",
                                           "detail": ("CURRENT_CYCLE_WORKING_MEMORY_RETRACE; local_safety_override_allowed"
                                                      if self.working_memory_enabled else
                                                      "stateless_local_reactive_return; rssi_confirmation_only")})
                elif action == "NEST_REACHED":
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "NEST_REACHED",
                                           "detail": "physical_home_region_and_rssi_confirmed"})
                elif action == "DELIVER":
                    # C3 only: consume the outbound route ALREADY frozen at
                    # this cycle's HARVEST_COMPLETE tick (Mechanism
                    # Correctness Audit fix, Blocker 1). scout.working_memory
                    # .entries must NOT be re-read here: by DELIVER time it
                    # has passed through every RETURN_HOME tick's
                    # pop_if_reached()/skip_unreachable() calls and holds an
                    # arbitrary un-popped remnant, not the genuine outbound
                    # path. em_energy_cost is still computed fresh here --
                    # it is this cycle's own energy spend, unaffected by WM
                    # mutation.
                    em_candidate_route = scout.em_frozen_outbound_route
                    em_energy_cost = 0.0
                    if self.experience_memory_enabled and scout.experience_memory is not None:
                        em_energy_cost = max(0.0, scout.em_cycle_start_internal_energy - scout.internal_energy)
                    delivered_trip_id = scout.trip_id - 1
                    if getattr(self, "development_environment_accounting", False):
                        ack = self._environment_accounting().credit_delivery(scout.scout_id)
                        nest_energy_before, delivered_energy, nest_energy_after = ack.before, ack.amount, ack.after
                    else:
                        nest_energy_before = self.nest_energy
                        delivered_energy = scout.last_delivered_energy
                        self.gross_delivered_energy += delivered_energy
                        self.nest_energy += delivered_energy
                        nest_energy_after = self.nest_energy
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": delivered_trip_id, "event": "DELIVER",
                                           "detail": (
                                               f"nest_energy_before={nest_energy_before}; "
                                               f"nest_energy_after={nest_energy_after}; "
                                               f"delivered_harvest_energy={delivered_energy:.6f}"
                                           )})
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": delivered_trip_id, "event": "NEST_ENERGY_UPDATED",
                                           "detail": f"previous_energy={nest_energy_before:.6f}; delivered_energy={delivered_energy:.6f}; new_energy={nest_energy_after:.6f}; target={self.nest_energy_target}"})
                    energy_timeline_writer.writerow({
                        "run_id": self.run_dir.name, "seed": self.seed,
                        "timestamp": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                        "event_type": "DELIVERY",
                        "previous_energy": nest_energy_before, "delivered_energy": delivered_energy,
                        "withdrawal_energy": 0.0, "new_energy": nest_energy_after,
                        "gross_delivered_energy": self.gross_delivered_energy,
                        "target": self.nest_energy_target,
                    })
                    # Delivery has priority. Only if the target remains
                    # unreached may this no-AIH Scout refill from the common
                    # Nest for its next exploratory cycle.
                    if not self._nest_target_reached():
                        if getattr(self, "development_environment_accounting", False):
                            withdrawal = self._environment_accounting().withdraw(scout.scout_id).amount
                        else:
                            required = max(0.0, self.internal_energy_capacity - scout.internal_energy)
                            withdrawal = min(required, self.nest_energy)
                        if withdrawal > 0.0:
                            if not getattr(self, "development_environment_accounting", False):
                                self.nest_energy -= withdrawal
                                self.total_nest_withdrawal += withdrawal
                                scout.internal_energy += withdrawal
                                scout.nest_withdrawn_energy += withdrawal
                            event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                                   "trip_id": scout.trip_id, "event": "NEST_ENERGY_WITHDRAWAL",
                                                   "detail": f"withdrawal={withdrawal:.6f}; net_nest_energy={self.nest_energy:.6f}; robot_energy={scout.internal_energy:.6f}"})
                            energy_timeline_writer.writerow({
                                "run_id": self.run_dir.name, "seed": self.seed,
                                "timestamp": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                "event_type": "ROBOT_RECHARGE_WITHDRAWAL",
                                "previous_energy": nest_energy_after, "delivered_energy": 0.0,
                                "withdrawal_energy": withdrawal, "new_energy": self.nest_energy,
                                "gross_delivered_energy": self.gross_delivered_energy,
                                "target": self.nest_energy_target,
                            })
                    if scout.phase == "EXPLORE" and not self._nest_target_reached():
                        if self.working_memory_enabled and scout.working_memory is not None:
                            memory = scout.working_memory
                            memory.reset()
                            scout.wm_last_logged_target_size = None
                            scout.wm_target_lock = None
                            scout.wm_stuck_ticks = 0
                            wm_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "seed": self.seed, "scout_id": scout.scout_id, "cycle_id": delivered_trip_id, "operation": "WM_RESET", "wm_size": 0, "detail": "cycle_completed"})
                            if getattr(self, "development_wm_local_motion", False):
                                memory.start_cycle(scout.cycle_id, home_qualified=True)
                            else:
                                memory.start_cycle(scout.cycle_id)
                            wm_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "seed": self.seed, "scout_id": scout.scout_id, "cycle_id": scout.cycle_id, "operation": "WM_RESET", "wm_size": memory.size, "detail": "next_cycle_local_origin"})
                        # C3 only: full-cycle validation (this cycle really
                        # DELIVERed) THEN selection for the new cycle. Order
                        # matters: validate the OLD cycle's result (reading
                        # experience_memory.active_experience_id, which
                        # still refers to the cycle that just completed)
                        # before start_cycle() below clears it for the new one.
                        if (self.experience_memory_enabled and scout.experience_memory is not None
                                and em_candidate_route is not None and scout.em_pending_resource_tag):
                            pruned_route, removed = _em_prune_loops(em_candidate_route)
                            if removed:
                                scout.experience_memory.loop_prune_count += 1
                                _log_em_events(scout.scout_id, delivered_trip_id, [{
                                    "event": "EXPERIENCE_LOOP_PRUNED",
                                    "old_route_length_m": _em_path_length(em_candidate_route),
                                    "new_route_length_m": _em_path_length(pruned_route),
                                    "detail": f"breadcrumbs_removed={removed}",
                                }])
                            result = scout.experience_memory.validate_and_store(
                                cycle_id=delivered_trip_id, resource_tag=scout.em_pending_resource_tag,
                                candidate_route=pruned_route, energy_cost=em_energy_cost,
                                harvest_elapsed_s=scout.harvest_elapsed_s, harvested_energy=delivered_energy,
                            )
                            _log_em_events(scout.scout_id, delivered_trip_id, result["events"])
                        scout.em_pending_resource_tag = None
                        scout.em_frozen_outbound_route = None
                        if self.experience_memory_enabled and scout.experience_memory is not None:
                            scout.em_cycle_start_internal_energy = scout.internal_energy
                            scout.em_target_lock = None; scout.em_stuck_ticks = 0; scout.em_shortcut_target_index = None
                            selection = scout.experience_memory.start_cycle(
                                scout.cycle_id, _EMPose(scout.em_odom_x_m, scout.em_odom_y_m, scout.em_odom_heading_rad),
                            )
                            if selection.get("selected"):
                                _log_em_events(scout.scout_id, scout.cycle_id, [{
                                    "event": "EXPERIENCE_SELECTED", "experience_id": selection["experience_id"],
                                    "local_resource_tag": selection["local_resource_tag"],
                                    "confidence_before": selection["confidence"], "resource_score": selection["resource_score"],
                                    "reason": selection["reason"],
                                }])
                        event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                               "trip_id": scout.trip_id, "event": "NEXT_CYCLE_START",
                                               "detail": f"cycle_id={scout.cycle_id}; {'working_memory_cycle_local_explore' if self.working_memory_enabled else 'memory_free_reactive_explore'}"})
                # C3 only: drain any EM shortcut/replay-abort events queued
                # by _em_guided_explore_command this tick (event-level only,
                # never per-tick-unconditional -- the buffer is empty on
                # almost every tick).
                if action != 'TASK_VETO' and scout.em_log_events:
                    _log_em_events(scout.scout_id, scout.cycle_id, scout.em_log_events)
                    scout.em_log_events = []
                if robot_depleted_started:
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "ROBOT_DEPLETED",
                                           "detail": "internal_energy_reached_zero"})
                    # C3 only: a cycle that was reusing a stored Experience
                    # and never reached DELIVER (depleted mid-cycle) is a
                    # failed reuse -- apply the bounded confidence penalty
                    # (never a deletion). See amendment doc Section I.
                    if ((not getattr(self, 'development_recovery_guard', False) or action != 'TASK_VETO')
                            and self.experience_memory_enabled and scout.experience_memory is not None
                            and scout.experience_memory.active_experience_id is not None):
                        result = scout.experience_memory.record_failed_reuse(scout.cycle_id)
                        _log_em_events(scout.scout_id, scout.cycle_id, result["events"])
                if contact_stall_started:
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "CONTACT_STALLED",
                                           "detail": scout.recovery_failure_detail or "three commanded steps produced no translation or rotation"})
                elif action == "CONTACT_RECOVERY_START":
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "CONTACT_RECOVERY_START",
                                           "detail": "bounded back-off and fresh-LiDAR reorientation"})
                elif action == "CONTACT_RECOVERY_RETRY":
                    event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": scout.scout_id,
                                           "trip_id": scout.trip_id, "event": "CONTACT_RECOVERY_RETRY",
                                           "detail": "first recovery moved but collision persisted; one final fresh-LiDAR maneuver"})
                if action in {
                    "RESOURCE_LIGHT_DETECTED", "HARVEST_COMPLETE", "NEST_REACHED", "DELIVER",
                    "CONTACT_RECOVERY_START", "CONTACT_RECOVERY_RETRY", "CONTACT_RECOVERY_COMPLETE",
                } or robot_depleted_started:
                    last_meaningful_event_time_s = round(float(self.env.time), 6)
                if recovery_results is not None:
                    self._recovery_runtime().record_after_physics(scout)
            if self.render_enabled and step % 3 == 0:
                self.env.render()
                self._draw_energy_marker()
                self._draw_scout_heading_markers()
            if self.mission_mode == "research" and self._nest_target_reached():
                mission_complete = True
                target_reached_time_s = round(float(self.env.time), 6)
                termination_time_s = target_reached_time_s
                termination_reason = "NEST_ENERGY_TARGET_REACHED"
                event_writer.writerow({"sim_time_s": target_reached_time_s, "scout_id": "COLONY",
                                       "trip_id": "", "event": "MISSION_COMPLETE",
                                       "detail": f"nest_energy={self.nest_energy:.6f}; target={self.nest_energy_target}; termination_reason=NEST_ENERGY_TARGET_REACHED"})
                break
            if self.mission_mode == "research" and self._colony_failure_all_depleted():
                mission_complete = True
                termination_time_s = round(float(self.env.time), 6)
                termination_reason = "COLONY_FAILURE_ALL_DEPLETED"
                state = self._termination_state_snapshot(last_meaningful_event_time_s, last_active_scout_id)
                event_writer.writerow({"sim_time_s": termination_time_s, "scout_id": "COLONY",
                                       "trip_id": "", "event": "COLONY_FAILURE_ALL_DEPLETED",
                                       "detail": json.dumps(state, sort_keys=True)})
                break
            if self.mission_mode == "trip_limited" and (
                    self._environment_accounting().trip_limit_reached()
                    if getattr(self, "development_environment_accounting", False)
                    else all(s.phase == "COMPLETE" for s in self.scouts)) :
                mission_complete = True
                termination_reason = "TRIP_LIMIT_REACHED"
                break

        if self.mission_mode == "research" and not mission_complete:
            termination_time_s = round(float(self.env.time), 6)
            event_writer.writerow({"sim_time_s": round(float(self.env.time), 6), "scout_id": "COLONY",
                                   "trip_id": "", "event": "EXPERIMENT_TERMINATED",
                                   "detail": f"reason=TIME_LIMIT_REACHED; nest_energy={self.nest_energy:.6f}; target={self.nest_energy_target}"})
        for scout in self.scouts:
            for row in scout.trip_rows:
                trip_writer.writerow({"scout_id": scout.scout_id, **row})
        trajectory.close(); event_file.close(); trip_file.close(); energy_timeline_file.close(); robot_energy_file.close(); transition_file.close(); wm_file.close(); em_file.close()

        delivered = self.nest_energy
        all_complete = all(s.phase == "COMPLETE" for s in self.scouts)
        has_controller_contact_failure = any(s.contact_stalled for s in self.scouts)
        has_stationary_turn_deadlock = any(
            s.persistent_stationary_turn_deadlock for s in self.scouts
        )
        if self.mission_mode == "research" and not mission_complete:
            termination_reason = "TIME_LIMIT_REACHED"
        result = {
            "status": "COMPLETED",
            "engineering_status": "COMPLETED",
            "mission_outcome": (
                "MISSION_SUCCESS" if self.mission_mode == "research" and termination_reason == "NEST_ENERGY_TARGET_REACHED"
                else "COLONY_FAILURE_ALL_DEPLETED" if self.mission_mode == "research" and termination_reason == "COLONY_FAILURE_ALL_DEPLETED"
                else "TIME_LIMIT_REACHED" if self.mission_mode == "research"
                else "SUCCESS" if all_complete else ("NO_SUCCESSFUL_DELIVERY" if delivered == 0 else "TIME_LIMIT_REACHED")
            ),
            # Resource-not-found and a time horizon are legitimate baseline
            # outcomes.  A controller contact stall is not: it must remain
            # visibly invalid until the engineering defect is removed.
            "experimental_validity": (
                "INVALID_CONTROLLER_CONTACT_FAILURE"
                if has_controller_contact_failure or has_stationary_turn_deadlock
                else "VALID"
            ),
            "experiment": (
                "CONDITION_3_EXPERIENCE_MEMORY_DEVELOPMENT" if self.experience_memory_enabled
                else "CONDITION_2_WORKING_MEMORY_DEVELOPMENT" if self.working_memory_enabled
                else "CONDITION_1_BASELINE_MULTI_SCOUT_LOCAL_REACTIVE"
            ),
            "scout_count": self.scout_count, "requested_trips_per_scout": self.trip_count,
            "simulation_time_s": round(float(self.env.time), 6), "nest_energy_units": delivered,
            "gross_delivered_energy": self.gross_delivered_energy,
            "total_robot_nest_withdrawal": self.total_nest_withdrawal,
            "net_nest_energy": self.nest_energy,
            "nest_energy_target": self.nest_energy_target,
            "target_reached": termination_reason == "NEST_ENERGY_TARGET_REACHED" if self.mission_mode == "research" else None,
            "target_reached_time_s": target_reached_time_s,
            "termination_reason": termination_reason,
            "termination_time_s": termination_time_s,
            "last_meaningful_event_time_s": last_meaningful_event_time_s,
            "termination_state": self._termination_state_snapshot(last_meaningful_event_time_s, last_active_scout_id),
            "mission_mode": self.mission_mode,
            "working_memory_enabled": self.working_memory_enabled, "experience_memory_enabled": self.experience_memory_enabled,
            "hormone_enabled": False, "exchange_enabled": False, "shared_map_created": False,
            "return_navigation": ("CURRENT_CYCLE_ODOMETRIC_BREADCRUMB_RETRACE_WITH_LOCAL_SAFETY" if self.working_memory_enabled else "STATELESS_LOCAL_REACTIVE_NO_RSSI_STEERING"),
            "nest_cue_definition": (
                "RSSI confirmation only with physical Nest-entry validation; "
                "not navigation, bearing, distance, route, map, or planner"
            ),
            "local_45_degree_turn_enabled": True,
            "isolation_assertions": {
                "visited_branch_memory": False, "route_breadcrumbs": self.working_memory_enabled,
                "cross_trip_preference": False, "message_bus": False, "global_planner": False,
            },
            "scouts": [{
                "scout_id": s.scout_id, "phase_at_termination": s.phase, "completed_trip_count": s.delivery_count, "started_trip_count": s.started_trip_count,
                "completed_cycle_count": s.completed_cycle_count, "active_cycle_id": s.cycle_id,
                "behavioral_outcome": self._behavioral_outcome(s), "resource_found_count": s.resource_found_count,
                "collection_count": s.collection_count, "delivery_count": s.delivery_count,
                "internal_energy_final": s.internal_energy, "internal_energy_min": s.minimum_internal_energy,
                "nest_withdrawn_energy": s.nest_withdrawn_energy, "depleted": s.depleted,
                "distance_m": s.distance_m, "coverage_cells_0_5m": len(coverage[s.scout_id]),
                "diagonal_turn_count": s.diagonal_turn_count,
                "blocked_turn_count": s.obstacle_turn_count,
                "blocked_sensor_samples": s.blocked_count,
                "contact_stalled": s.contact_stalled,
                "contact_recovery_count": s.contact_recovery_count,
                "persistent_stationary_turn_deadlock": s.persistent_stationary_turn_deadlock,
                "max_consecutive_stationary_rotation_steps": s.max_stationary_rotation_steps,
                "reactive_oscillation_warning": s.obstacle_turn_count >= 20 and s.obstacle_turn_count / max(1, s.diagonal_turn_count) >= 0.80,
                "working_memory_entries": s.working_memory.size if s.working_memory else 0,
                "working_memory_max_size": s.working_memory.max_size if s.working_memory else 0,
                "working_memory_reads": s.working_memory.read_count if s.working_memory else 0,
                "working_memory_pops": s.working_memory.pop_count if s.working_memory else 0,
                "working_memory_resets": s.working_memory.reset_count if s.working_memory else 0,
                "working_memory_prunes": s.working_memory.prune_count if s.working_memory else 0,
                "working_memory_route_reacquisitions": s.working_memory.skip_count if s.working_memory else 0,
                "experience_memory_records": s.experience_memory.size if s.experience_memory else 0,
                "experience_memory_creations": s.experience_memory.creation_count if s.experience_memory else 0,
                "experience_memory_updates": s.experience_memory.update_count if s.experience_memory else 0,
                "experience_memory_selections": s.experience_memory.selection_count if s.experience_memory else 0,
                "experience_memory_evictions": s.experience_memory.eviction_count if s.experience_memory else 0,
                "experience_memory_replay_aborts": s.experience_memory.replay_abort_count if s.experience_memory else 0,
                "experience_memory_shortcut_attempts": s.experience_memory.shortcut_attempt_count if s.experience_memory else 0,
                "experience_memory_shortcut_successes": s.experience_memory.shortcut_success_count if s.experience_memory else 0,
                "experience_memory_shortcut_distance_improved": s.experience_memory.shortcut_distance_improved_count if s.experience_memory else 0,
                "experience_memory_shortcut_aborts": s.experience_memory.shortcut_abort_count if s.experience_memory else 0,
                "experience_memory_loop_prunes": s.experience_memory.loop_prune_count if s.experience_memory else 0,
                "experience_memory_best_route_replacements": s.experience_memory.best_route_replacement_count if s.experience_memory else 0,
                "experience_memory_route_rejections": s.experience_memory.route_rejected_count if s.experience_memory else 0,
            } for s in self.scouts],
        }
        (self.run_dir / "swarm_summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result
