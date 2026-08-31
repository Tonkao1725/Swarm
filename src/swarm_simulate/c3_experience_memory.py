"""C3 Experience Memory -- persistent, per-Scout, cross-cycle memory of
validated outbound routes.

Pure data/logic module: no environment, sensor, Nest, Resource-coordinate, or
RNG dependency, mirroring c2_working_memory.py's own module discipline. It
never reads simulator ground-truth pose; every coordinate it stores or
transforms is either a WM-local breadcrumb (already recorded by
CycleWorkingMemory) or a scalar from the caller's own persistent EM odometry
accumulator (itself built only from the same per-tick moved/heading_delta
values WM already consumes -- see swarm_baseline.py).

Design references (read before changing this file):
  docs/C3_EXPERIENCE_MEMORY_DESIGN_AUDIT.md
  docs/C3_EXPERIENCE_MEMORY_DESIGN_AMENDMENT_ROUTE_IMPROVEMENT.md
  docs/C3_EXPERIENCE_MEMORY_FINAL_DESIGN_CLARIFICATION.md
  docs/C3_EXPERIENCE_MEMORY_INTER_CYCLE_HEADING_AUDIT.md
  docs/C3_EXPERIENCE_MEMORY_PERSISTENT_SE2_ODOMETRY_DESIGN.md  (authoritative)
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math

MAX_RECORDS = 4
LOOP_PRUNE_TOLERANCE_M = 0.28          # same constant as WM's pop_if_reached tolerance
LOOP_PRUNE_MIN_SEGMENT = 6             # >= 6 breadcrumbs (>=1.5 m at spacing_m=0.25) between prunable pair
LOOP_PRUNE_MAX_PASSES = 3
ROUTE_REPLACEMENT_EPSILON_M = 0.05     # candidate must be shorter by more than this to replace stored best
SHORTCUT_LOOKAHEAD_N = 4               # fixed, not tuned -- see amendment doc Section C


def wrap(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


@dataclass(frozen=True)
class SE2Pose:
    x_m: float
    y_m: float
    heading_rad: float


def transform_route(
    route: list[tuple[float, float]], source: SE2Pose, current: SE2Pose,
) -> list[tuple[float, float]]:
    """Re-express `route` (Scout-local waypoints recorded relative to
    `source`) relative to `current`'s own local frame, via the full SE(2)
    transform T_current^-1 . T_source. Both `source` and `current` must
    already be expressed in the SAME persistent EM odometry frame -- never
    simulator world coordinates (see PERSISTENT_SE2_ODOMETRY_DESIGN.md
    Section E for the full derivation this implements verbatim).
    """
    cos_s, sin_s = math.cos(source.heading_rad), math.sin(source.heading_rad)
    cos_c, sin_c = math.cos(current.heading_rad), math.sin(current.heading_rad)
    out: list[tuple[float, float]] = []
    for x_i, y_i in route:
        em_x = source.x_m + x_i * cos_s - y_i * sin_s
        em_y = source.y_m + x_i * sin_s + y_i * cos_s
        dx = em_x - current.x_m
        dy = em_y - current.y_m
        cx = dx * cos_c + dy * sin_c
        cy = -dx * sin_c + dy * cos_c
        out.append((cx, cy))
    return out


def path_length(route: list[tuple[float, float]]) -> float:
    total = 0.0
    for (x0, y0), (x1, y1) in zip(route, route[1:]):
        total += math.hypot(x1 - x0, y1 - y0)
    return total


def prune_loops(
    route: list[tuple[float, float]], *,
    tolerance_m: float = LOOP_PRUNE_TOLERANCE_M,
    minimum_segment_count: int = LOOP_PRUNE_MIN_SEGMENT,
    max_passes: int = LOOP_PRUNE_MAX_PASSES,
) -> tuple[list[tuple[float, float]], int]:
    """Candidate-route loop pruning (amendment doc Section A). Operates on a
    plain list COPY passed in by the caller; never touches any live WM
    object -- the caller is responsible for never passing a live object here.
    Index 0 (origin) and the final index (harvest point) are always kept as
    anchors (never removed), though either may serve as the retained
    boundary of a pruned span. Returns (pruned_route, breadcrumbs_removed).
    """
    route = list(route)
    removed_total = 0
    for _ in range(max_passes):
        n = len(route)
        if n <= minimum_segment_count + 1:
            break
        best: tuple[int, int, int] | None = None  # (i, j, span)
        for i in range(0, n - minimum_segment_count):
            for j in range(i + minimum_segment_count, n):
                dist = math.hypot(route[j][0] - route[i][0], route[j][1] - route[i][1])
                if dist <= tolerance_m:
                    span = j - i
                    if best is None or span > best[2]:
                        best = (i, j, span)
        if best is None:
            break
        i, j, span = best
        route = route[: i + 1] + route[j:]
        removed_total += span - 1
    return route, removed_total


@dataclass
class ExperienceRecord:
    experience_id: str
    scout_id: int
    source_cycle_id: int
    local_resource_tag: str
    route: list[tuple[float, float]]
    departure_em_x_m: float
    departure_em_y_m: float
    departure_em_heading_rad: float
    best_path_distance_m: float
    route_energy_cost: float
    harvest_elapsed_s: float
    harvest_rate_observed: float
    resource_score: float
    confidence: float = 0.50
    success_count: int = 1
    failure_count: int = 0
    last_used_cycle_id: int | None = None
    route_improvement_count: int = 0


class ScoutExperienceMemory:
    """Persistent, per-Scout, cross-cycle Experience Memory.

    Never shared between Scouts (each ScoutState owns exactly one instance
    when experience_memory_enabled). Never read by RETURN_HOME. Selection is
    a fixed, deterministic ranking -- no RNG, no AIH/hormone state.
    """

    def __init__(self, *, enabled: bool, scout_id: int) -> None:
        self.enabled = bool(enabled)
        self.scout_id = int(scout_id)
        self.records: dict[str, ExperienceRecord] = {}
        self._next_experience_id = 1
        # active-replay bookkeeping (reset every cycle via start_cycle())
        self.active_experience_id: str | None = None
        self.active_route: list[tuple[float, float]] = []
        self.active_route_pointer: int = 1  # index 0 is the origin; targets start at 1
        self.active_departure_pose: SE2Pose | None = None
        # Shortcut Fallback Correction: episode-local memory of
        # (source_pointer, target_index) shortcut candidates that aborted
        # during THIS replay episode. Consulted only to avoid immediately
        # re-attempting the identical blocked candidate -- never persisted
        # beyond the episode, never affects confidence/route/eviction. Reset
        # here (start_cycle) and in abandon_replay() -- i.e. every time a
        # new replay episode begins or the current one ends.
        self.blocked_shortcut_pairs: set[tuple[int, int]] = set()
        # diagnostic counters (mirrors CycleWorkingMemory's own counter style)
        self.creation_count = 0
        self.update_count = 0
        self.selection_count = 0
        self.eviction_count = 0
        self.replay_success_count = 0
        self.replay_abort_count = 0
        self.shortcut_attempt_count = 0
        self.shortcut_success_count = 0
        self.shortcut_abort_count = 0
        # Mechanism Correctness Audit (Blocker 3): a subset of
        # shortcut_success_count where the shortcut also measurably reduced
        # travelled distance (shortcut_distance_saved_m > 0). Reaching the
        # waypoint (shortcut_success_count) is navigation success only and
        # is NOT redefined by this counter.
        self.shortcut_distance_improved_count = 0
        self.loop_prune_count = 0
        self.best_route_replacement_count = 0
        self.route_rejected_count = 0

    @property
    def size(self) -> int:
        return len(self.records) if self.enabled else 0

    def start_cycle(self, cycle_id: int, departure_pose: SE2Pose) -> dict:
        """Called once per cycle, at the same moment WM's own start_cycle()
        fires (i.e. only ever while the Scout is Home-confirmed -- see
        INTER_CYCLE_HEADING_AUDIT.md Section C). Selects (deterministically)
        the best usable Experience, if any, and prepares the transformed
        replay route. Returns a dict describing the selection for logging."""
        self.active_departure_pose = departure_pose
        self.active_route = []
        self.active_route_pointer = 1
        self.active_experience_id = None
        # Shortcut Fallback Correction: a new replay episode starts with a
        # clean slate -- a shortcut that aborted last cycle may legitimately
        # succeed this cycle (different departure pose/local conditions).
        self.blocked_shortcut_pairs = set()
        if not self.enabled or not self.records:
            return {"selected": False, "reason": "NO_USABLE_EXPERIENCE"}
        best_tag = max(
            self.records,
            key=lambda tag: (self.records[tag].confidence, self.records[tag].resource_score),
        )
        record = self.records[best_tag]
        source_pose = SE2Pose(record.departure_em_x_m, record.departure_em_y_m, record.departure_em_heading_rad)
        transformed = transform_route(record.route, source_pose, departure_pose)
        self.active_route = transformed
        self.active_experience_id = best_tag
        self.selection_count += 1
        return {
            "selected": True, "reason": "HIGHEST_CONFIDENCE_SCORE",
            "experience_id": record.experience_id, "local_resource_tag": best_tag,
            "confidence": record.confidence, "resource_score": record.resource_score,
            "route_points": len(transformed),
        }

    # ---- replay pointer/target helpers (data only; movement/safety stays
    # in swarm_baseline.py, exactly mirroring how CycleWorkingMemory never
    # itself decides a movement command) --------------------------------
    def current_target(self, target_index: int | None = None) -> tuple[float, float] | None:
        idx = self.active_route_pointer if target_index is None else target_index
        if not self.active_route or idx >= len(self.active_route):
            return None
        return self.active_route[idx]

    def lookahead_window(self, n: int = SHORTCUT_LOOKAHEAD_N) -> list[int]:
        if not self.active_route:
            return []
        lo = self.active_route_pointer + 1
        hi = min(len(self.active_route), self.active_route_pointer + 1 + n)
        return list(range(lo, hi))

    def commit_reach(self, target_index: int) -> None:
        """The Scout has physically arrived within tolerance of
        active_route[target_index]. Advance the pointer past it (and past
        any intermediate waypoints it skipped, if this was a shortcut)."""
        self.active_route_pointer = target_index + 1
        if self.active_route_pointer >= len(self.active_route):
            self.active_route = []  # exhausted -- hand back to plain EXPLORE

    def abandon_replay(self) -> None:
        self.active_route = []
        self.active_experience_id = None
        # Shortcut Fallback Correction: the episode this blacklist belonged
        # to is over.
        self.blocked_shortcut_pairs = set()

    # ---- post-cycle validation (called once, at the DELIVER hook, or on
    # a failure that ends an EM-guided cycle before DELIVER) -------------
    def record_failed_reuse(self, cycle_id: int) -> dict:
        """The cycle that was reusing `active_experience_id` did not reach
        DELIVER (e.g. Scout depleted mid-Return). Apply the existing
        bounded confidence penalty to the record that was being reused;
        never delete it (floor, not blacklist)."""
        events: list[dict] = []
        if self.enabled and self.active_experience_id and self.active_experience_id in self.records:
            rec = self.records[self.active_experience_id]
            before = rec.confidence
            rec.failure_count += 1
            rec.confidence = max(0.10, rec.confidence - 0.20)
            events.append({
                "event": "EXPERIENCE_ROUTE_REJECTED", "experience_id": rec.experience_id,
                "local_resource_tag": rec.local_resource_tag,
                "confidence_before": before, "confidence_after": rec.confidence,
                "reason": "cycle_failed_before_deliver",
            })
        self.active_experience_id = None
        self.active_route = []
        return {"events": events}

    def validate_and_store(
        self, *, cycle_id: int, resource_tag: str, candidate_route: list[tuple[float, float]],
        energy_cost: float, harvest_elapsed_s: float, harvested_energy: float,
    ) -> dict:
        """Full-cycle validation (amendment doc Section F): call ONLY when
        the cycle actually reached DELIVER. `candidate_route` must already
        be a plain list COPY (never the live WM object), already
        loop-pruned by the caller via prune_loops(). Creates a new record,
        updates/replaces the reused record's route, or replaces a
        different pre-existing record for the same tag, per the approved
        rules (amendment doc E-I)."""
        events: list[dict] = []
        if not self.enabled or self.active_departure_pose is None:
            return {"events": events}
        candidate_distance = path_length(candidate_route)
        harvest_rate = harvested_energy / max(harvest_elapsed_s, 1e-9)
        resource_score = harvest_rate / max(candidate_distance + energy_cost, 1e-9)
        dep = self.active_departure_pose
        reused = self.active_experience_id

        if resource_tag in self.records:
            rec = self.records[resource_tag]
            was_reuse = reused == resource_tag
            before = rec.confidence
            if was_reuse:
                rec.success_count += 1
                rec.confidence = min(1.0, rec.confidence + 0.10)
            rec.last_used_cycle_id = cycle_id
            rec.resource_score = resource_score
            if candidate_distance < rec.best_path_distance_m - ROUTE_REPLACEMENT_EPSILON_M:
                old_len = rec.best_path_distance_m
                rec.route = candidate_route
                rec.best_path_distance_m = candidate_distance
                rec.route_energy_cost = energy_cost
                rec.harvest_elapsed_s = harvest_elapsed_s
                rec.harvest_rate_observed = harvest_rate
                rec.departure_em_x_m, rec.departure_em_y_m, rec.departure_em_heading_rad = (
                    dep.x_m, dep.y_m, dep.heading_rad
                )
                rec.route_improvement_count += 1
                self.best_route_replacement_count += 1
                events.append({
                    "event": "EXPERIENCE_BEST_ROUTE_REPLACED", "experience_id": rec.experience_id,
                    "local_resource_tag": resource_tag, "old_route_length_m": old_len,
                    "new_route_length_m": candidate_distance,
                    "distance_saved_m": old_len - candidate_distance,
                    "energy_cost": energy_cost,
                })
            else:
                self.route_rejected_count += 1
                events.append({
                    "event": "EXPERIENCE_ROUTE_REJECTED", "experience_id": rec.experience_id,
                    "local_resource_tag": resource_tag, "old_route_length_m": rec.best_path_distance_m,
                    "candidate_route_length_m": candidate_distance, "reason": "not_shorter",
                    "energy_cost": energy_cost,
                })
            if was_reuse:
                self.update_count += 1
                events.append({
                    "event": "EXPERIENCE_UPDATED", "experience_id": rec.experience_id,
                    "local_resource_tag": resource_tag,
                    "confidence_before": before, "confidence_after": rec.confidence,
                    "energy_cost": energy_cost,
                })
        else:
            if len(self.records) >= MAX_RECORDS:
                evict_tag = min(
                    self.records,
                    key=lambda t: (self.records[t].confidence, self.records[t].last_used_cycle_id or -1),
                )
                events.append({
                    "event": "EXPERIENCE_EVICTED", "experience_id": self.records[evict_tag].experience_id,
                    "local_resource_tag": evict_tag,
                })
                del self.records[evict_tag]
                self.eviction_count += 1
            eid = f"S{self.scout_id}-E{self._next_experience_id}"
            self._next_experience_id += 1
            self.records[resource_tag] = ExperienceRecord(
                experience_id=eid, scout_id=self.scout_id, source_cycle_id=cycle_id,
                local_resource_tag=resource_tag, route=candidate_route,
                departure_em_x_m=dep.x_m, departure_em_y_m=dep.y_m, departure_em_heading_rad=dep.heading_rad,
                best_path_distance_m=candidate_distance, route_energy_cost=energy_cost,
                harvest_elapsed_s=harvest_elapsed_s, harvest_rate_observed=harvest_rate,
                resource_score=resource_score, confidence=0.50, success_count=1,
                last_used_cycle_id=cycle_id,
            )
            self.creation_count += 1
            events.append({
                "event": "EXPERIENCE_CREATED", "experience_id": eid, "local_resource_tag": resource_tag,
                "route_length_m": candidate_distance, "resource_score": resource_score,
                "energy_cost": energy_cost,
            })

        self.active_experience_id = None
        self.active_route = []
        return {"events": events}
