"""Gate 1/2 development architecture checks; no real conditions are implemented."""
import ast
import builtins
from dataclasses import FrozenInstanceError, asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/swarm_simulate"
sys.path.insert(0, str(SOURCE))
from sensor_recovery_core import BodyMotion, Command, DevelopmentRecovery, LocalObservation
from sensor_recovery_guard import DevelopmentRecoveryGuard
from sensor_recovery_types import ClearanceAssessment, ClearanceVerdict, LocalCoverageGrid, CellObservation, TemporalAuthorization


def local_import_closure(start):
    visited = set()
    pending = [start]
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        tree = ast.parse((SOURCE / (name + ".py")).read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports = [entry.name.split(".")[0] for entry in node.names]
            elif isinstance(node, ast.ImportFrom):
                imports = [(node.module or "").split(".")[0]]
            else:
                continue
            pending.extend(n for n in imports if (SOURCE / (n + ".py")).exists())
    return sorted(visited)


def main():
    checks = {}
    mechanisms = {"experience_memory", "c3_experience_memory", "c2_working_memory",
                  "working_memory", "experience_exchange", "exchange", "aih",
                  "experiment_modes", "swarm_baseline", "autonomous_foraging_controller"}
    closures = {name: local_import_closure(name) for name in
                ("sensor_recovery_types", "sensor_recovery_core", "sensor_recovery_sim", "sensor_recovery_guard",
                 "local_clearance_provider", "local_clearance_sim", "sensor_recovery_temporal")}
    checks["clearance_provider_only_local_contract"] = closures["local_clearance_provider"] == [
        "local_clearance_provider", "sensor_recovery_temporal", "sensor_recovery_types"]
    checks["common_temporal_no_provider_dependency"] = closures["sensor_recovery_temporal"] == [
        "sensor_recovery_temporal", "sensor_recovery_types"]
    checks["raw_clearance_sensor_no_provider_or_controller_dependency"] = closures["local_clearance_sim"] == [
        "local_clearance_sim", "sensor_recovery_types"]
    checks["guard_only_common_dependencies"] = closures["sensor_recovery_guard"] == [
        "sensor_recovery_core", "sensor_recovery_guard", "sensor_recovery_temporal", "sensor_recovery_types"]
    checks["common_modules_no_mechanism_dependencies"] = all(
        not mechanisms.intersection(closure) for closure in closures.values())
    checks["core_no_adapter_dependency"] = closures["sensor_recovery_core"] == ["sensor_recovery_core", "sensor_recovery_types"]
    checks["sensor_adapter_no_navigation_dependency"] = "sensor_recovery_core" not in closures["sensor_recovery_sim"]
    checks["contract_no_implementation_dependency"] = closures["sensor_recovery_types"] == ["sensor_recovery_types"]
    core_ast = ast.parse((SOURCE / "sensor_recovery_core.py").read_text())
    core_names = {n.id for n in ast.walk(core_ast) if isinstance(n, ast.Name)}
    checks["no_condition_selection_in_common_core"] = not core_names.intersection(
        {"condition", "condition_id", "experiment_mode", "C1", "C2", "C3", "C4", "C5"})
    guard_ast = ast.parse((SOURCE / "sensor_recovery_guard.py").read_text())
    guard_names = {n.id for n in ast.walk(guard_ast) if isinstance(n, ast.Name)}
    checks["guard_no_condition_or_task_selection"] = not guard_names.intersection(
        {"condition", "condition_id", "experiment_mode", "Search", "Harvest", "Deliver",
         "experience", "exchange", "aih", "C1", "C2", "C3", "C4", "C5"})

    # These are reference test fixtures, NOT executable research condition configs.
    # All mechanisms are poisoned: common recovery must use none, even for C5.
    condition_fixtures = {}
    original_import = builtins.__import__
    def guarded_import(name, *args, **kwargs):
        if name.split(".")[0] in mechanisms:
            raise AssertionError("Common recovery tried to import " + name)
        return original_import(name, *args, **kwargs)
    for label in ("C1", "C2", "C3", "C4", "C5"):
        alias = "_recovery_architecture_fixture_" + label
        spec = importlib.util.spec_from_file_location(alias, SOURCE / "sensor_recovery_core.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[alias] = module
        try:
            with patch("builtins.__import__", guarded_import):
                spec.loader.exec_module(module)
                observation = module.LocalObservation(1, .1, module.BodyMotion(0, 0, 0),
                                                      False, True, (2.,) * 8)
                decision = module.DevelopmentRecovery().decide(observation, module.Command(.22, 0))
            condition_fixtures[label] = asdict(decision)
        finally:
            del sys.modules[alias]
    checks["all_future_condition_labels_use_identical_common_interface"] = all(
        d == condition_fixtures["C1"] for d in condition_fixtures.values())
    checks["no_mechanism_instantiation_needed"] = len(condition_fixtures) == 5
    guard_fixtures = {}
    with patch("builtins.__import__", guarded_import):
        for label in condition_fixtures:
            guard = DevelopmentRecoveryGuard()
            guard_fixtures[label] = asdict(guard.decide(
                LocalObservation(1, .1, BodyMotion(0, 0, 0), False, True, (2.,) * 8, False,
                                 (ClearanceAssessment(1, Command(.22, 0), .1, .25, .020,
                                                      1, 1, 0, 0, ClearanceVerdict.SAFE,
                                                      temporal=TemporalAuthorization(0.,0.,0.,.1,1.,0.)),), 0.),
                Command(.22, 0), now_s=0.))
    checks["guard_identical_for_all_reference_labels_without_mechanisms"] = all(
        value == guard_fixtures["C1"] for value in guard_fixtures.values())

    a, b = DevelopmentRecovery(), DevelopmentRecovery()
    b_before = vars(b).copy()
    o = LocalObservation(1, .1, BodyMotion(0, 0, 0), True, True, (2.,) * 8)
    a.decide(o, Command(.22, 0))
    checks["per_robot_state_isolation"] = vars(b) == b_before and a.state == "BACK_OFF"
    rejected = 0
    grid = LocalCoverageGrid(1, -.6, -.6, .01, 1, 1, (CellObservation.UNKNOWN,))
    assessment = ClearanceAssessment(1, Command(), .1, .25, .02, 1, 0, 0, 1, ClearanceVerdict.UNKNOWN)
    for value, field in ((o, "contact"), (o.body, "forward_m"), (Command(), "linear_mps"),
                         (grid, "valid"), (assessment, "verdict")):
        try:
            setattr(value, field, 999)
        except FrozenInstanceError:
            rejected += 1
    checks["immutable_mechanism_boundary_values"] = rejected == 5
    try:
        LocalObservation(1, .1, BodyMotion(0, 0, 0), False, True, (2.,) * 8, experience={})
        checks["disabled_mechanism_payload_rejected"] = False
    except TypeError:
        checks["disabled_mechanism_payload_rejected"] = True

    historical = json.loads((ROOT / "docs/cleanup_audit_20261005/protected_hashes.json").read_text())
    protected = {p: h for p, h in historical.items() if p == "main.py" or p.startswith(("src/", "config/"))}
    changed = [p for p, h in protected.items() if not (ROOT / p).exists()
               or hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != h]
    checks["historical_main_source_config_unchanged"] = not changed
    result = {"classification": "DEVELOPMENT_ARCHITECTURE_REVIEW; NOT_A_FREEZE",
              "pass": all(checks.values()), "checks": checks, "dependency_closures": closures,
              "reference_fixture_results": condition_fixtures, "guard_reference_results": guard_fixtures,
              "historical_files_checked": len(protected), "historical_files_changed": changed,
              "limitation": "Checks common recovery isolation, not real C1-C5 composition or full navigation"}
    (ROOT / "docs/sensor_recovery_architecture_v1_evidence.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    for name, passed in checks.items():
        print(name, "PASS" if passed else "FAIL")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
