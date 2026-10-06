"""Opt-in deterministic contract fixtures, not scientific condition runs."""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import sys
import subprocess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/swarm_simulate"))
from sensor_recovery_types import BodyMotion, Command, LocalObservation, RecoveryStatus, ClearanceAssessment, ClearanceVerdict, TemporalAuthorization
from sensor_recovery_guard import DevelopmentRecoveryGuard
from sensor_recovery_core import DevelopmentRecovery


def sample(sequence, **changes):
    # Explicit trusted synthetic provider fixture, not physical certification.
    assessments = tuple(ClearanceAssessment(sequence, c, .1, .25, .020, 1, 1, 0, 0,
                                           ClearanceVerdict.SAFE, temporal=TemporalAuthorization(sequence*.1, sequence*.1, 0., .1, sequence*.1+1., 0.),
                                           contact_departure="AWAY" if c.linear_mps < 0 else "NONE")
                        for c in (Command(.22, 0), Command(-.22, 0), Command(0, .9), Command(0, -.9)))
    return replace(LocalObservation(sequence, .1, BodyMotion(0., 0., 0.), False,
                                    True, (2.,) * 8, True, assessments, sequence*.1), **changes)


class Fixture:
    def __init__(self):
        self.guard = DevelopmentRecoveryGuard()
        self.sequence = 0
        self.previous = Command()
        self.rows = []
        # Task state is a test-only caller stub, never passed into recovery.
        self.task = dict(search_progress=0, resource_decision="preserved", experience=0,
                         exchange=0, aih=0, condition_state=0)

    def step(self, **changes):
        self.sequence += 1
        body = BodyMotion(self.previous.linear_mps * .1, 0., self.previous.angular_radps * .1)
        observation = sample(changes.get("sequence", self.sequence),
                             **({"body": body} | {k: v for k, v in changes.items() if k != "sequence"}))
        requested = Command(.22, 0)
        result = self.guard.decide(observation, requested, now_s=observation.captured_at_s)
        result = self.guard.authorize_application(result, observation, observation.captured_at_s)
        before = self.task.copy()
        if result.task_progress_allowed:
            self.task["search_progress"] += 1
            self.task["resource_decision"] = "normal_decision_" + str(self.task["search_progress"])
            for key in ("experience", "exchange", "aih", "condition_state"):
                self.task[key] += 1
        assert result.task_progress_allowed or self.task == before
        # Independent prescribed ideal kinematics, after decision, recorder only.
        truth = dict(forward_m=result.command.linear_mps * .1,
                     yaw_rad=result.command.angular_radps * .1)
        encoder = dict(center_m=result.command.linear_mps * .1,
                       yaw_rad=result.command.angular_radps * .1,
                       provenance="ideal shaft fixture, not body sensing")
        self.rows.append(dict(requested_command=asdict(requested), applied_command=asdict(result.command),
                              encoder_estimate=encoder, controller_visible_observations=asdict(observation),
                              controller_recovery_decision=asdict(result),
                              controller_estimate=dict(forward_m=self.guard._core.estimated_forward_m,
                                                       yaw_rad=self.guard._core.estimated_yaw_rad),
                              validation_only=truth, task_state=self.task.copy()))
        self.previous = result.command
        return result

    def complete(self):
        result = self.step(contact=True)
        for _ in range(40):
            result = self.step()
            if result.status in (RecoveryStatus.COMPLETED, RecoveryStatus.FAILED):
                break
        assert result.status == RecoveryStatus.COMPLETED
        return result


def run():
    traces, checks = {}, {}
    f = Fixture()
    assert f.step().status == RecoveryStatus.PASS_THROUGH
    a = f.complete()
    frozen = f.task.copy()
    assert f.step().status == RecoveryStatus.COMPLETED and f.task == frozen
    for bad_id in (a.episode_id + 1, True):
        try:
            f.guard.reset(bad_id)
            raise AssertionError("stale reset accepted")
        except ValueError:
            pass
    f.guard.reset(a.episode_id)
    assert vars(f.guard._core) == vars(DevelopmentRecovery())
    assert f.step().reason == "RESET_HANDOFF" and f.task == frozen
    assert f.step().status == RecoveryStatus.PASS_THROUGH
    b = f.step(contact=True)
    assert b.episode_id == a.episode_id + 1 and b.status == RecoveryStatus.ACTIVE
    core = f.guard._core
    assert (core.travel_m, core.rotation_rad, core.elapsed_s, core.verify_count,
            core.invalid_count, core.stalled_count) == (0., 0., 0., 0, 0, 0)
    try:
        f.guard.reset(b.episode_id)
        raise AssertionError("active reset accepted")
    except ValueError:
        pass
    checks["complete_reset_normal_new_episode_no_carryover"] = True
    checks["task_suspension_and_terminal_latch"] = True
    checks["stale_active_and_noninteger_acknowledgment_rejected"] = True
    traces["complete_reset_new_episode"] = f.rows

    mutations = {
        "body_dropout": {"body": BodyMotion(0., 0., 0., False)},
        "range_dropout": {"clearances_m": (None,) * 8},
        "contact_dropout": {"contact_valid": False},
        "rear_invalid": {"clearances_m": (2.,) * 4 + (None,) + (2.,) * 3},
        "uncertified_sparse_coverage": {"clearance_assessments": ()},
        "inconsistent_sequence": {"sequence": 20},
        "stale_sequence": {"sequence": 1},
    }
    for name, mutation in mutations.items():
        f = Fixture()
        f.step()
        result = f.step(**mutation)
        assert result.status == RecoveryStatus.ACTIVE and result.command == Command()
        assert f.guard._core.estimated_forward_m == 0.
        if name == "inconsistent_sequence":
            f.sequence = 20
        elif name == "stale_sequence":
            f.sequence = 1
        result = f.step()
        assert result.status == RecoveryStatus.COMPLETED and result.command == Command()
        checks[name + "_single_stop_and_fresh_sensor_resolution"] = True
        traces[name + "_single"] = f.rows

        f = Fixture()
        f.step()
        for _ in range(3):
            result = f.step(**mutation)
        assert result.status == RecoveryStatus.FAILED and result.command == Command()
        episode = result.episode_id
        f.guard.reset(episode)
        assert vars(f.guard._core) == vars(DevelopmentRecovery())
        # Reset preserves anti-replay high-water mark.
        if name == "inconsistent_sequence":
            f.sequence = 20
        elif name == "stale_sequence":
            f.sequence = 1
        assert f.step().reason == "RESET_HANDOFF"
        assert f.step().status == RecoveryStatus.PASS_THROUGH
        result = f.step(contact=True)
        assert result.status == RecoveryStatus.ACTIVE and result.episode_id == episode + 1
        assert f.guard._core.travel_m == 0 and f.guard._core.rotation_rad == 0
        checks[name + "_repeated_failure_explicit_retry"] = True
        traces[name + "_repeated"] = f.rows

    f = Fixture()
    f.step(contact=True)
    for _ in range(60):
        result = f.step(body=BodyMotion(0., 0., 0.))
        if result.status == RecoveryStatus.FAILED:
            break
    assert result.status == RecoveryStatus.FAILED and result.reason == "RECOVERY_TIMEOUT"
    assert sum(abs(row["encoder_estimate"]["center_m"]) for row in f.rows) > .1
    assert f.guard._core.travel_m == 0
    checks["no_body_progress_timeout_not_encoder_success"] = True
    # This stalled body fixture independently overrides outcome, not controller inputs.
    for row in f.rows:
        row["validation_only"] = dict(forward_m=0., yaw_rad=0.)
    traces["no_body_progress_timeout"] = f.rows

    f = Fixture()
    f.step(contact=True)
    f.step(body=BodyMotion(0., 0., 0., False))
    assert f.step().status == RecoveryStatus.ACTIVE
    assert f.guard._core.travel_m == 0
    checks["maneuver_dropout_resumes_without_inventing_lost_progress"] = True
    traces["active_dropout"] = f.rows

    f = Fixture()
    result = f.complete()
    f.guard.reset(result.episode_id)
    previous_sequence = f.sequence
    assert f.step(sequence=previous_sequence).status == RecoveryStatus.ACTIVE
    # Rejected evidence cannot consume reset: the next fresh packet must first
    # perform the unconditional zero handoff, then the sensing hold can resolve.
    f.sequence = previous_sequence
    handoff = f.step()
    assert handoff.status == RecoveryStatus.PASS_THROUGH
    assert handoff.reason == "RESET_HANDOFF" and handoff.command == Command()
    assert not handoff.task_progress_allowed
    assert f.step().status == RecoveryStatus.COMPLETED
    checks["reset_preserves_replay_protection"] = True
    traces["reset_replay"] = f.rows

    f = Fixture()
    result = f.guard.decide(sample(1), Command(.23, 0))
    assert result.status == RecoveryStatus.FAILED and result.command == Command()
    checks["uncertified_command_envelope_fails_closed"] = True

    f = Fixture()
    f.step()
    result = f.step(sequence=1.5)
    assert result.status == RecoveryStatus.ACTIVE and result.command == Command()
    checks["noninteger_sequence_stops"] = True
    traces["noninteger_sequence"] = f.rows

    # Independent geometry witness: tiny obstacle centered halfway between rays.
    # It is within the forward swept footprint, but intersects none of eight rays.
    from shapely.geometry import Point, LineString
    import math
    distance, angle, radius = .27, math.pi / 8, .004
    obstacle = Point(distance * math.cos(angle), distance * math.sin(angle)).buffer(radius)
    rays = [LineString([(0., 0.), (2.25 * math.cos(i * math.pi / 4),
                                        2.25 * math.sin(i * math.pi / 4))]) for i in range(8)]
    assert not any(ray.intersects(obstacle) for ray in rays)
    swept = LineString([(0., 0.), (.022, 0.)]).buffer(.25)
    assert swept.intersects(obstacle)
    f = Fixture()
    result = f.step(clearance_assessments=())
    assert result.command == Command() and result.status == RecoveryStatus.ACTIVE
    checks["sparse_ray_blind_obstacle_guard_fails_closed"] = True
    traces["sparse_ray_blind_obstacle"] = f.rows

    # Validator has no argument/channel into the guard, even on replay.
    sequences = [sample(1), sample(2, contact=True), sample(3, body=BodyMotion(-.022, 0., 0.))]
    outputs = []
    for contradictory_truth in (0., 1000.):
        guard = DevelopmentRecoveryGuard()
        outputs.append([asdict(guard.decide(o, Command(.22, 0), now_s=o.captured_at_s)) for o in sequences])
    assert outputs[0] == outputs[1]
    checks["validator_invariance"] = True
    denied = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve())],
                            capture_output=True, text=True, timeout=30)
    assert denied.returncode == 2 and "Explicit --enable-prototype required" in denied.stderr
    checks["explicit_development_opt_in_required"] = True
    return dict(classification="NOT_RESEARCH_DATA; SYNTHETIC_LOCAL_COVERAGE_FIXTURES",
                checks=checks, pass_all=all(checks.values()), traces=traces,
                blind_region_witness=dict(center_distance_m=distance, angle_rad=angle,
                                          obstacle_radius_m=radius, ray_hits=0, swept_collision=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--enable-prototype", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "results/recovery_episode_lifecycle_v1/run.json")
    args = parser.parse_args()
    if not args.enable_prototype:
        parser.error("Explicit --enable-prototype required")
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(len(result["checks"]), "checks PASS; SHA256", hashlib.sha256(args.output.read_bytes()).hexdigest())
