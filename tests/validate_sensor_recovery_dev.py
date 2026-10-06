"""Explicitly opted-in, non-research sensor/recovery physical fixtures."""
import argparse
import ast
from dataclasses import asdict, replace, fields
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "swarm_simulate"))
from sensor_recovery_core import Command, BodyMotion, LocalObservation, DevelopmentRecovery


def boundary_checks():
    checks = {}
    clear = LocalObservation(1, .1, BodyMotion(0, 0, 0), False, True, (2.0,) * 8)
    a, b = DevelopmentRecovery(), DevelopmentRecovery()
    # Deliberately contradictory validator records remain outside decide().
    for validation in ({"distance_m": 1000, "collision": True}, {"distance_m": -1, "collision": False}):
        decision = a.decide(clear, Command(.22, 0)) if validation["collision"] else b.decide(clear, Command(.22, 0))
        if validation["collision"]:
            first = decision
        else:
            checks["validator_invariance"] = first == decision
    checks["stale_sample_stops"] = a.decide(clear, Command(.22, 0)).command == Command()
    checks["robot_state_isolation"] = b.state == "NORMAL" and b.invalid_count == 0
    forbidden = {"pose", "env", "geometry", "resource", "experience", "energy", "collision", "stop_flag"}
    checks["pose_free_schema"] = not forbidden.intersection(f.name for f in fields(LocalObservation))
    tree = ast.parse((ROOT / "src/swarm_simulate/sensor_recovery_core.py").read_text())
    imports = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    imports += [x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names]
    checks["controller_import_boundary"] = set(imports) <= {"math", "sensor_recovery_types"}
    c = DevelopmentRecovery()
    invalid = replace(clear, clearances_m=(2.,) * 4 + (None,) + (2.,) * 3)
    checks["invalid_rear_stops"] = c.decide(invalid, Command(-.22, 0)).command == Command()
    c = DevelopmentRecovery()
    nan = replace(clear, body=BodyMotion(float("nan"), 0, 0))
    checks["nan_motion_stops"] = c.decide(nan, Command(.22, 0)).command == Command()
    c = DevelopmentRecovery()
    checks["unbounded_motion_stops"] = c.decide(replace(clear, body=BodyMotion(100, 0, 0)), Command()).command == Command()
    guard = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve())],
                           capture_output=True, text=True, timeout=30)
    checks["explicit_opt_in_required"] = guard.returncode == 2 and "Explicit --enable-prototype required" in guard.stderr
    return checks


def run_case(name, directory):
    import irsim
    from sensor_recovery_sim import PrototypeLocalSensorsV1, DevelopmentPhysics, GroundTruthValidator
    contact_cases = {"frontal_wall_contact", "angled_wall_contact", "recovery_completion"}
    walls = []
    if name in contact_cases or name in {"temporary_obstruction_release", "recovery_timeout_failure"}:
        angle = .5 if name == "angled_wall_contact" else 0.0
        wall_x = 1.0 + .34 / math.cos(angle)
        walls.append([wall_x, 1.0, angle])
    if name in {"temporary_obstruction_release", "recovery_timeout_failure"}:
        walls.append([.66, 1.0, 0])
    world = directory / (name + ".yaml")
    obstacle_text = "\n".join(
        f"  - {{shape: {{name: rectangle, length: 0.18, width: 2.0}}, state: {wall}}}"
        for wall in walls)
    world.write_text("""world: {height: 4, width: 4, step_time: 0.1, sample_time: 0.1, collision_mode: stop}
robot:
  kinematics: {name: diff}
  shape: {name: circle, radius: 0.25}
  state: [1.0, 1.0, 0.0]
  vel_max: [0.8, 1.0]
""" + ("obstacle:\n" + obstacle_text + "\n" if walls else "obstacle: []\n"), encoding="utf-8")
    env = irsim.make(str(world), display=False, disable_all_plot=True)
    sensors, physics, validator = PrototypeLocalSensorsV1(env), DevelopmentPhysics(env), GroundTruthValidator(env)
    controller = DevelopmentRecovery()
    requested = Command(-.22, 0) if name == "unobstructed_reverse" else Command(0, .9) if name == "in_place_rotation" else Command(.22, 0)
    rows = []
    try:
        next_observation = sensors.read()
        for tick in range(65):
            if name == "temporary_obstruction_release" and tick == 10:
                # Predetermined fixture event; no controller request or validator feedback.
                for obj in env.objects:
                    if obj is not env.robot_list[0]:
                        obj.set_state([10., 10., 0.])
                next_observation = sensors.read()
            observation = next_observation
            if name == "invalid_observation":
                observation = replace(observation, body=replace(observation.body, valid=False))
            if name == "missing_observation":
                observation = replace(observation, clearances_m=(None,) * 8)
            decision = controller.decide(observation, requested)
            scale = 0.0 if name == "commanded_without_body_progress" else .001 if name == "commanded_little_body_progress" else 1.0
            wheel = physics.step(decision.command, scale)
            next_observation = sensors.read()
            # Validator runs after the action; result is only serialized.
            truth = validator.read()
            rows.append({"tick": tick, "requested_command": asdict(requested),
                         "applied_command": asdict(decision.command),
                         "controller_visible_observation": asdict(observation),
                         "observation_for_applied_command_received_next_tick": asdict(next_observation),
                         "encoder_estimate_for_applied_command": asdict(wheel),
                         "controller_recovery_decision": asdict(decision),
                         "controller_estimate": {"forward_m": controller.estimated_forward_m,
                                                 "lateral_m": controller.estimated_lateral_m,
                                                 "yaw_rad": controller.estimated_yaw_rad},
                         "validation_only": truth})
            if decision.state in {"COMPLETE", "FAILED"}:
                break
            if name in {"unobstructed_forward", "unobstructed_reverse", "in_place_rotation"} and tick == 9:
                break
    finally:
        env.end()
    reasons = [r["controller_recovery_decision"]["reason"] for r in rows]
    final = controller.state
    total_truth = sum(r["validation_only"]["distance_m"] for r in rows)
    signed_wheel = sum(r["encoder_estimate_for_applied_command"]["center_m"] for r in rows)
    complete_expected = name in contact_cases or name == "temporary_obstruction_release"
    if complete_expected:
        passed = final == "COMPLETE" and "OBSERVED_CLEAR_REVERSE" in reasons and "LOCAL_RECOVERY_COMPLETE" in reasons
    elif name in {"invalid_observation", "missing_observation"}:
        passed = final == "FAILED" and all(r["applied_command"] == asdict(Command()) for r in rows)
    elif name in {"commanded_without_body_progress", "commanded_little_body_progress", "recovery_timeout_failure"}:
        passed = final == "FAILED" and "RECOVERY_TIMEOUT" in reasons
        if name.startswith("commanded_"):
            passed = passed and any(abs(r["encoder_estimate_for_applied_command"]["center_m"]) > .01 and r["validation_only"]["distance_m"] < .001 for r in rows)
    else:
        passed = final == "NORMAL" and total_truth > 0 if name != "in_place_rotation" else final == "NORMAL" and total_truth < 1e-9 and sum(r["validation_only"]["yaw_rad"] for r in rows) > 0
        if name == "unobstructed_reverse":
            passed = passed and signed_wheel < 0 and rows[-1]["controller_estimate"]["forward_m"] < 0
    return {"scenario": name, "pass": bool(passed), "final_state": final,
            "truth_travel_m": total_truth, "signed_encoder_center_m": signed_wheel,
            "sensor_estimated_body_travel_m": sum(math.hypot(
                r["observation_for_applied_command_received_next_tick"]["body"]["forward_m"],
                r["observation_for_applied_command_received_next_tick"]["body"]["lateral_m"])
                for r in rows),
            "rows": rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--enable-prototype", action="store_true")
    parser.add_argument("--output-root", type=Path, default=ROOT / "results/sensor_recovery_contract_v1")
    args = parser.parse_args()
    if not args.enable_prototype:
        parser.error("Explicit --enable-prototype required; historical runtime is untouched")
    os.environ["MPLBACKEND"] = "Agg"
    protected_paths = [ROOT / "main.py", *(ROOT / "config").glob("*"),
                       *(ROOT / "src/swarm_simulate").glob("*.py")]
    protected = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in protected_paths if p.is_file()}
    cases = ["unobstructed_forward", "unobstructed_reverse", "in_place_rotation",
             "frontal_wall_contact", "angled_wall_contact", "temporary_obstruction_release",
             "commanded_without_body_progress", "commanded_little_body_progress",
             "invalid_observation", "missing_observation", "recovery_completion", "recovery_timeout_failure"]
    with tempfile.TemporaryDirectory(prefix="swarm_recovery_contract_") as tmp:
        results = [run_case(name, Path(tmp)) for name in cases]
    boundary = boundary_checks()
    # Full physical trace replay with fabricated validator values cannot alter
    # actions: it supplies exactly the same local observations to a fresh core.
    replay_equal = True
    for scenario in results:
        replay = DevelopmentRecovery()
        for row in scenario["rows"]:
            d = row["controller_visible_observation"]
            o = LocalObservation(d["sequence"], d["dt_s"], BodyMotion(**d["body"]),
                                 d["contact"], d["contact_valid"], tuple(d["clearances_m"]))
            fabricated_validation = {"collision": not row["validation_only"]["collision"], "distance_m": 1e6}
            decision = replay.decide(o, Command(**row["requested_command"]))
            replay_equal &= asdict(decision) == row["controller_recovery_decision"]
    boundary["full_trace_validator_independence"] = bool(replay_equal)
    changes = [p for p, h in protected.items() if hashlib.sha256(Path(p).read_bytes()).hexdigest() != h]
    regression = []
    for test in ["tests/validate_runtime_interfaces.py", "tests/validate_condition_isolation.py"]:
        p = subprocess.run([sys.executable, "-B", test], cwd=ROOT, capture_output=True, text=True, timeout=30)
        regression.append({"test": test, "exit_code": p.returncode, "stdout": p.stdout, "stderr": p.stderr})
    passed = all(r["pass"] for r in results) and all(boundary.values()) and not changes and all(r["exit_code"] == 0 for r in regression)
    args.output_root.mkdir(parents=True, exist_ok=True)
    output = args.output_root / "results.json"
    output.write_text(json.dumps({"classification": "NOT_RESEARCH_DATA; IDEAL_PROTOTYPE_SENSORS",
                                  "pass": passed, "scenarios": results, "boundary_checks": boundary,
                                  "source_config_changes_during_tests": changes, "regression": regression}, indent=2), encoding="utf-8")
    for r in results:
        print(r["scenario"], "PASS" if r["pass"] else "FAIL", r["final_state"], f"truth_travel={r['truth_travel_m']:.6f}")
    print("Boundary:", boundary)
    print("Evidence:", output)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
