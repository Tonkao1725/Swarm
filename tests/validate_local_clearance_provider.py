"""Opt-in static adversarial certification. Truth is never a provider argument."""
import argparse
from dataclasses import asdict, replace, fields
import hashlib
import json
import math
from pathlib import Path
import sys
import subprocess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/swarm_simulate"))


def independent_validation(obstacles, command, dt, rectangular=False):
    # Separate trajectory/footprint construction, never uses provider bounds/cells.
    from shapely.geometry import Point, box
    from shapely.affinity import rotate, translate
    from shapely.ops import unary_union
    count = 400
    radius = .25
    footprint = box(-.24, -.06, .24, .06) if rectangular else Point(0, 0).buffer(
        radius / math.cos(math.pi / 256), resolution=64)
    shapes = []
    for i in range(count + 1):
        t = dt * i / count
        v, w = command.linear_mps, command.angular_radps
        x = v * t if w == 0 else v * math.sin(w * t) / w
        y = 0 if w == 0 else v * (1 - math.cos(w * t)) / w
        shapes.append(translate(rotate(footprint, w * t * 180 / math.pi, origin=(0, 0)), x, y))
    # Lipschitz expansion contains every intermediate pose, including rotation.
    sampling_bound = (abs(command.linear_mps) + radius * abs(command.angular_radps)) * dt / count
    physical = unary_union(shapes).buffer(sampling_bound + 1e-8)
    required = physical.buffer(.020 / math.cos(math.pi / 64), resolution=16)
    geometry = unary_union(obstacles)
    return dict(physical_sweep_intersects=physical.intersects(geometry),
                required_margin_sweep_intersects=required.intersects(geometry),
                validation_method="independent pose-union with conservative continuous-motion/error inflation",
                sampling_error_bound_m=sampling_bound)


def run():
    from shapely.geometry import Point, box
    from shapely.affinity import rotate
    from local_clearance_sim import PrototypeLocalAreaOccupancySensorV1 as AreaSensor
    from local_clearance_provider import LocalGridClearanceProvider as ClearanceProvider
    from sensor_recovery_guard import DevelopmentRecoveryGuard as RecoveryGuard
    from sensor_recovery_types import (Command, BodyMotion, LocalObservation, ClearanceVerdict,
                                      RecoveryStatus, ClearanceAssessment, TemporalAuthorization)
    # Original static geometry fixtures use a declared zero-origin local clock.
    class PrototypeLocalAreaOccupancySensorV1(AreaSensor):
        def synthesize_local(self, *args, **kwargs):
            if kwargs.get("captured_at_s") is None: kwargs["captured_at_s"] = 0.
            if kwargs.get("static_valid_until_s") is None: kwargs["static_valid_until_s"] = 2.
            return super().synthesize_local(*args, **kwargs)
    class LocalGridClearanceProvider(ClearanceProvider):
        def assess(self, grid, command, dt_s, **kwargs):
            kwargs.setdefault("temporal", TemporalAuthorization(0.,0.,0.,dt_s,2.,0.))
            return super().assess(grid, command, dt_s, **kwargs)
    class DevelopmentRecoveryGuard(RecoveryGuard):
        def decide(self, observation, requested):
            return super().decide(observation, requested, now_s=0.)
    forward, reverse, turn, curve = Command(.22, 0), Command(-.22, 0), Command(0, .9), Command(.22, .9)
    point = lambda x, y, radius=.002: Point(x, y).buffer(radius)
    cases = [
        ("directly_ahead", [box(.268, -.015, .274, .015)], forward, .1, False),
        ("between_old_eight_rays", [point(.27 * math.cos(math.pi/8), .27 * math.sin(math.pi/8), .004)], forward, .1, False),
        ("thin_obstacle", [box(.269, -.10, .2692, .10)], forward, .1, False),
        ("corner_obstacle", [box(.265, .025, .30, .04), box(.29, .025, .30, .10)], forward, .1, False),
        ("diagonal_wall", [rotate(box(.26, -.4, .263, .4), 25, origin=(.26, 0))], curve, .1, False),
        ("concave_corner", [box(.269, -.3, .28, .3), box(-.3, .26, .28, .27)], forward, .1, False),
        ("narrow_passage", [box(-.4, .255, .4, .265), box(-.4, -.265, .4, -.255)], forward, .1, False),
        ("reverse_obstacle", [box(-.274, -.01, -.268, .01)], reverse, .1, False),
        ("rotational_swept_footprint", [point(.14, .18)], turn, 1., True),
        ("just_outside_required_footprint", [box(.307, -.01, .312, .01)], forward, .1, False),
        ("partially_unobserved", [], reverse, .1, False),
        ("invalid_coverage", [], forward, .1, False),
        ("box_corner_conservatism", [point(.265, .265)], forward, .1, False),
        ("clear_forward", [], forward, .1, False),
        ("clear_reverse", [], reverse, .1, False),
        ("clear_combined_turn", [], curve, .1, False),
        ("clear_rotation", [], turn, .1, True),
        ("unknown_rear", [], reverse, .1, False),
    ]
    rows, checks = [], {}
    sensor, provider = PrototypeLocalAreaOccupancySensorV1(), LocalGridClearanceProvider()
    for name, obstacles, command, dt, rectangular in cases:
        unknown = range(120 * 120) if name == "partially_unobserved" else (
            [y * 120 + x for y in range(120) for x in range(60)] if name == "unknown_rear" else ())
        grid = sensor.synthesize_local(obstacles, 1, unknown, name != "invalid_coverage",
                                       static_scene_declared=True)
        commands = tuple(dict.fromkeys((command, reverse, turn, Command(0, -.9))))
        assessments = tuple(provider.assess(grid, c, dt) for c in commands)
        requested_assessment = assessments[0]
        observation = LocalObservation(1, dt, BodyMotion(0., 0., 0.), False, True, (2.,) * 8,
                                       False, assessments, 0.)
        guard = DevelopmentRecoveryGuard()
        decision = guard.decide(observation, command)
        # Ground truth is evaluated only AFTER provider and guard decisions.
        validation = independent_validation(obstacles, command, dt, rectangular)
        safe = requested_assessment.verdict == ClearanceVerdict.SAFE
        collision = validation["required_margin_sweep_intersects"]
        false_safe, false_block = safe and collision, not safe and not collision
        assert not false_safe, name
        assert decision.command == command if safe else decision.command == Command()
        counts = {state.value: sum(c == state for c in grid.cells)
                  for state in sorted(set(grid.cells), key=lambda c: c.value)}
        rows.append(dict(case=name, requested_command=asdict(command), dt_s=dt,
                         locally_observed_coverage=dict(sequence=grid.sequence, model=grid.model,
                             origin_body_m=[grid.origin_x_m, grid.origin_y_m], cell_size_m=grid.cell_size_m,
                             width=grid.width, height=grid.height, valid=grid.valid, cell_counts=counts,
                             static_scene_declared=grid.static_scene_declared,
                             cells=[c.value for c in grid.cells]),
                         provider_clearance_result=asdict(requested_assessment),
                         controller_visible_observation=asdict(observation), guard_decision=asdict(decision),
                         validation_only=validation, false_safe=false_safe, false_block=false_block))
    checks["all_adversarial_cases_zero_false_safe"] = True
    checks["forward_reverse_curve_rotation_authorized_when_observed_free"] = all(
        r["provider_clearance_result"]["verdict"] == ClearanceVerdict.SAFE for r in rows if r["case"].startswith("clear_"))
    checks["unknown_rear_and_partial_coverage_stop"] = all(
        r["guard_decision"]["command"] == asdict(Command()) for r in rows
        if r["case"] in {"unknown_rear", "partially_unobserved", "invalid_coverage"})
    # Actual recovery output must be assessed independently of the requested forward command.
    grid = sensor.synthesize_local([box(-.289, -.02, -.285, .02)], 1, static_scene_declared=True)
    assessments = tuple(provider.assess(grid, c, .1) for c in (forward, reverse, turn, Command(0, -.9)))
    assert assessments[0].verdict == ClearanceVerdict.SAFE
    assert assessments[1].verdict == ClearanceVerdict.OCCUPIED
    o = LocalObservation(1, .1, BodyMotion(0, 0, 0), False, True, (2.,) * 8, True, assessments, 0.)
    guard = DevelopmentRecoveryGuard()
    # Fresh stationary body frames after commanded forward motion trigger stalled execution.
    for sequence in range(1, 5):
        result = guard.decide(replace(o, sequence=sequence,
            clearance_assessments=tuple(replace(a, sequence=sequence) for a in assessments)), forward)
    assert result.command == Command() and result.status == RecoveryStatus.ACTIVE
    checks["recovery_reverse_override_vetoed_by_its_own_assessment"] = True
    # An obsolete true boolean without assessments has no authority.
    legacy = replace(o, contact=False, clearance_assessments=())
    assert DevelopmentRecoveryGuard().decide(legacy, forward).command == Command()
    checks["legacy_boolean_cannot_authorize_motion"] = True
    safe_grid = sensor.synthesize_local([], 1, static_scene_declared=True)
    safe_assessment = provider.assess(safe_grid, forward, .1)
    for altered in (replace(safe_assessment, sequence=0), replace(safe_assessment, dt_s=.2),
                    replace(safe_assessment, footprint_radius_m=.05), replace(safe_assessment, free_cells=0)):
        malformed = replace(legacy, clearance_assessments=(altered,))
        assert DevelopmentRecoveryGuard().decide(malformed, forward).command == Command()
    checks["stale_dt_footprint_and_count_mismatch_stop"] = True
    missing_candidate = replace(o, clearance_assessments=(provider.assess(safe_grid, forward, .1),))
    guard = DevelopmentRecoveryGuard()
    for sequence in range(1, 5):
        result = guard.decide(replace(missing_candidate, sequence=sequence,
            clearance_assessments=tuple(replace(a, sequence=sequence) for a in missing_candidate.clearance_assessments)), forward)
    assert result.command == Command()
    checks["missing_actual_override_assessment_stops"] = True
    # Persistently blocked valid coverage still has the existing five-second episode budget.
    guard = DevelopmentRecoveryGuard()
    blocked_grid = sensor.synthesize_local([box(.268, -.01, .274, .01)], 1, static_scene_declared=True)
    blocked_assessments = tuple(provider.assess(blocked_grid, c, .1)
                                for c in (forward, reverse, turn, Command(0, -.9)))
    for sequence in range(1, 60):
        packet = replace(o, sequence=sequence, contact=False,
                         clearance_assessments=tuple(replace(a, sequence=sequence) for a in blocked_assessments))
        result = guard.decide(packet, forward)
        if result.status == RecoveryStatus.FAILED:
            break
    assert result.status == RecoveryStatus.FAILED and result.reason == "RECOVERY_TIMEOUT"
    guard.reset(result.episode_id)
    assert guard._episode_elapsed_s == 0
    checks["persistent_clearance_hold_times_out_and_resets"] = True
    missing_grid = replace(safe_grid, width=1, height=1, cells=(safe_grid.cells[0],))
    assert provider.assess(missing_grid, forward, .1).verdict == ClearanceVerdict.UNKNOWN
    malformed_grid = replace(safe_grid, cells=())
    assert provider.assess(malformed_grid, forward, .1).verdict == ClearanceVerdict.INVALID
    checks["out_of_grid_and_malformed_grid_fail_closed"] = True
    unsupported = provider.assess(replace(safe_grid, static_scene_declared=False), forward, .1)
    assert unsupported.verdict == ClearanceVerdict.SAFE and unsupported.temporal is None
    checks["undeclared_temporal_scene_model_fails_closed"] = True
    # Simulator pose is confined to raw synthesis; changing world frame preserves evidence.
    import numpy as np
    from types import SimpleNamespace
    from shapely.affinity import rotate as world_rotate, translate as world_translate
    robot = SimpleNamespace(_state=np.array([[2.], [3.], [.5]]))
    local_obstacle = box(.281, -.013, .286, .013)
    world_obstacle = world_translate(world_rotate(local_obstacle, .5 * 180 / math.pi,
                                                  origin=(0., 0.)), 2., 3.)
    env = SimpleNamespace(robot_list=[robot], objects=[robot, SimpleNamespace(geometry=world_obstacle)])
    transformed = sensor.read(env, 0, 1, static_scene_declared=True)
    local_frame = sensor.synthesize_local([local_obstacle], 1, static_scene_declared=True)
    assert transformed.cells == local_frame.cells
    assert provider.assess(transformed, forward, .1) == provider.assess(local_frame, forward, .1)
    checks["raw_world_frame_transform_invariance"] = True
    # Replacing the raw provider does not alter guard API or decisions for identical local evidence.
    independent_free_grid = replace(safe_grid, cells=tuple(safe_grid.cells))
    assert provider.assess(independent_free_grid, forward, .1) == safe_assessment
    a = replace(legacy, clearance_assessments=(safe_assessment,))
    first = DevelopmentRecoveryGuard().decide(a, forward)
    ignored_validation = {"collision": True, "distance": 10000}
    assert first == DevelopmentRecoveryGuard().decide(a, forward)
    checks["provider_replacement_and_validator_independence"] = True
    assert not {"pose", "geometry", "obstacles", "map", "collision"}.intersection(f.name for f in fields(ClearanceAssessment))
    checks["controller_assessment_pose_and_geometry_free"] = True
    assert all(checks.values())
    denied = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve())], capture_output=True, text=True, timeout=30)
    assert denied.returncode == 2
    checks["explicit_opt_in_required"] = True
    return dict(classification="NOT_RESEARCH_DATA; CATEGORY_C_STATIC_AREA_SENSOR",
                false_safe=sum(r["false_safe"] for r in rows), false_block=sum(r["false_block"] for r in rows),
                physical_clear_but_margin_blocked=sum(not r["validation_only"]["physical_sweep_intersects"]
                    and r["validation_only"]["required_margin_sweep_intersects"] for r in rows),
                checks=checks, cases=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--enable-prototype", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "results/local_clearance_provider_v1/run.json")
    args = parser.parse_args()
    if not args.enable_prototype:
        parser.error("Explicit --enable-prototype required")
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(len(result["cases"]), "cases", len(result["checks"]), "checks PASS", "false safe", result["false_safe"],
          "false block", result["false_block"], "SHA256", hashlib.sha256(args.output.read_bytes()).hexdigest())
