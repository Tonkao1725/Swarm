"""Stage 4 integrated task journal, frozen guard and application boundary."""
import argparse
from dataclasses import asdict, fields, is_dataclass, replace
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from gate1_stage4_support import Fixture
from validate_gate1_stage0_stage1 import plain
from validate_task_transactions import configured
from sensor_recovery_types import BodyMotion, Command, RecoveryStatus


def run():
    checks, rows = {}, []
    def step(f, name, scene='clear', body=BodyMotion(0., 0., 0.), mutate=None):
        before = plain(f.scout)
        nest = (f.runner.nest_energy, f.runner.gross_delivered_energy, f.runner.total_nest_withdrawal)
        result = f.step(scene, body, mutate)
        proposal, obs, decision, applied, allow = f.runtime._receipts[0]
        if not allow:
            assert plain(f.scout) == before, name
            assert (f.runner.nest_energy, f.runner.gross_delivered_energy, f.runner.total_nest_withdrawal) == nest
            assert result[2] == 'TASK_VETO' and not applied.task_progress_allowed
        rows.append(dict(case=name, proposal=asdict(proposal), observation=asdict(obs),
                         decision=asdict(decision), application=asdict(applied), before=before,
                         after=plain(f.scout), final_command=result[:3],
                         guard_state=f.guard._core.state, controller_estimate=dict(
                             forward_m=f.guard._core.estimated_forward_m, lateral_m=f.guard._core.estimated_lateral_m,
                             yaw_rad=f.guard._core.estimated_yaw_rad), simulator_ground_truth=None))
        checks[name] = True
        return result, applied

    for kind in ('explore_forward', 'explore_random', 'harvest_active', 'harvest_complete',
                 'harvest_loss', 'return_ordinary', 'return_home', 'deliver_cycle', 'em_reach'):
        f = Fixture(kind)
        expected_r, expected_s, expected_obs, owner = configured(kind)
        expected_r._synthesize_task_observation = lambda _: expected_obs
        expected = expected_r._command_for(expected_s, None)
        result, applied = step(f, 'ordinary_' + kind)
        assert result[:3] == expected[:3] and plain(f.scout) == plain(expected_s)
        assert applied.task_progress_allowed
        proposal = f.runtime._receipts[0][0]
        try: f.runtime._tasks.resolve(proposal, f.scout, proposal.observation_sequence)
        except ValueError: pass
        else: raise AssertionError('Duplicate task commit')
    checks['accepted_task_proposals_commit_once'] = True

    for kind in ('explore_forward', 'explore_random', 'harvest_active', 'harvest_complete',
                 'return_ordinary', 'return_wm_pop', 'em_reach', 'em_shortcut', 'deliver_cycle'):
        f = Fixture(kind)
        result, applied = step(f, 'contact_suspend_' + kind, 'front')
        assert result[:2] == (-.22, 0.) and applied.status == RecoveryStatus.ACTIVE

    for scene in ('front', 'rear', 'occupied', 'unknown_contact', 'unknown'):
        f = Fixture()
        result, applied = step(f, 'entry_' + scene, scene)
        assert not applied.task_progress_allowed
        assert result[:2] == ((-.22, 0.) if scene == 'front' else (.22, 0.) if scene == 'rear' else (0., 0.))
    for name, mutation in (
        ('invalid_body', lambda o: replace(o, body=BodyMotion(0., 0., 0., False))),
        ('stale_capture', lambda o: replace(o, captured_at_s=o.captured_at_s - .1)),
        ('missing_coverage', lambda o: replace(o, clearance_assessments=())),
    ):
        f = Fixture()
        result, applied = step(f, 'entry_' + name, mutate=mutation)
        assert result[:2] == (0., 0.) and applied.status == RecoveryStatus.ACTIVE

    def to_turn(f):
        step(f, 'to_turn_entry_' + str(len(rows)), 'front')
        for _ in range(5): step(f, 'to_turn_progress_' + str(len(rows)), body=BodyMotion(-.022, 0., 0.))
        assert f.guard._core.state == 'TURN'

    for name, body in (('wrong_sign', BodyMotion(.022, 0., 0.)), ('lateral', BodyMotion(-.022, .001, 0.)),
                       ('unexpected_yaw', BodyMotion(-.022, 0., .001))):
        f = Fixture();step(f, name + '_entry', 'front')
        _, applied = step(f, 'backoff_' + name, body=body)
        assert applied.status == RecoveryStatus.FAILED and applied.command == Command()
    f = Fixture();step(f, 'backoff_invalid_entry', 'front')
    _, applied = step(f, 'backoff_invalid', body=BodyMotion(0., 0., 0., False))
    assert applied.command == Command() and applied.status == RecoveryStatus.ACTIVE
    for name, body in (('opposite_yaw', BodyMotion(0., 0., -.09)), ('translation', BodyMotion(.001, 0., .09))):
        f = Fixture();to_turn(f)
        _, applied = step(f, 'turn_' + name, body=body)
        assert applied.status == RecoveryStatus.FAILED and applied.command == Command()
    f = Fixture();to_turn(f)
    _, applied = step(f, 'turn_invalid', body=BodyMotion(0., 0., 0., False))
    assert applied.status == RecoveryStatus.ACTIVE and applied.command == Command()

    def to_verify(f):
        to_turn(f)
        for _ in range(9): step(f, 'turn_signed_progress_' + str(len(rows)), body=BodyMotion(0., 0., .09))
        assert f.guard._core.state == 'VERIFY'
    f = Fixture();to_verify(f)
    _, applied = step(f, 'verify_stationary_1');assert applied.status == RecoveryStatus.ACTIVE
    _, applied = step(f, 'verify_stationary_2');assert applied.status == RecoveryStatus.COMPLETED
    assert f.guard._core.travel_m >= .1 and f.guard._core.rotation_rad >= .7853981633974483
    _, latched = step(f, 'complete_latch', 'rear', BodyMotion(.01, 0., .05));assert latched == applied
    try: f.runtime.reset(0, applied.episode_id + 1)
    except ValueError: pass
    else: raise AssertionError('Wrong reset accepted')
    checks['wrong_reset_id_rejected'] = True
    for scene in ('front', 'rear', 'clear'):
        f = Fixture();to_verify(f);step(f, scene + '_verify1');_, terminal = step(f, scene + '_verify2')
        f.runtime.reset(0, terminal.episode_id)
        result, handoff = step(f, 'reset_handoff_' + scene, scene, BodyMotion(.02, .01, .09))
        assert result[:2] == (0., 0.) and handoff.reason == 'RESET_HANDOFF'
        assert f.guard._core.state == 'NORMAL' and f.guard._core.previous_command == Command()
        result, following = step(f, 'reset_following_' + scene, scene)
        assert result[:2] == ((-.22, 0.) if scene == 'front' else (.22, 0.) if scene == 'rear' else (.22, 0.))
        assert following.task_progress_allowed == (scene == 'clear')
    for fault in ('lost_clearance', 'stale_clearance'):
        f = Fixture();to_verify(f);step(f, fault + '_stationary1')
        _, result = step(f, 'verify_' + fault, 'occupied' if fault == 'lost_clearance' else 'clear',
                         mutate=(lambda o: replace(o, captured_at_s=o.captured_at_s - .1)) if fault == 'stale_clearance' else None)
        assert result.status == RecoveryStatus.ACTIVE and result.command == Command()
    f = Fixture();step(f, 'timeout_entry', 'front')
    for _ in range(60):
        _, result = step(f, 'backoff_no_progress_' + str(len(rows)))
        if result.status == RecoveryStatus.FAILED: break
    assert result.reason == 'RECOVERY_TIMEOUT'
    _, same = step(f, 'failed_latch', 'front');assert same == result
    f.runtime.reset(0, result.episode_id)
    _, result = step(f, 'failed_reset_handoff', 'front');assert result.reason == 'RESET_HANDOFF'

    for fault in ('delayed', 'expiry', 'packet_replacement', 'sequence', 'command', 'id', 'replay'):
        f = Fixture()
        def application(result, obs, clock):
            if fault == 'delayed': return result, obs, clock + .021
            if fault == 'expiry': return result, obs, clock + .001  # certificate rebind below ends at clock+dt
            if fault == 'packet_replacement': return result, replace(obs, body=BodyMotion(.001, 0., 0.)), clock
            if fault == 'sequence': return result, replace(obs, sequence=obs.sequence + 1), clock
            if fault == 'command': return replace(result, command=Command(0., .9)), obs, clock
            if fault == 'id': return replace(result, authorization_id=result.authorization_id + 1), obs, clock
            if fault == 'replay':
                assert f.runtime.boundaries[0].apply(result, obs, clock).command == result.command
                return result, obs, clock
        f.runner._development_recovery_application = application
        mutation = (lambda o: replace(o, clearance_assessments=tuple(replace(a, temporal=replace(
            a.temporal, valid_until_s=o.captured_at_s + o.dt_s)) for a in o.clearance_assessments))) if fault == 'expiry' else None
        result, applied = step(f, 'application_' + fault, mutate=mutation)
        assert result[:2] == (0., 0.) and applied.reason == 'APPLICATION_NOT_TEMPORALLY_AUTHORIZED'

    # Mixed helper: ordinary turns preserved, capped legacy reverse authority removed.
    f = Fixture('explore_escape')
    f.scout.escape_direction = 1.;f.scout.escape_turn_count = f.runner.escape_turn_limit
    f.scout.recovery_stage = 'BACK_OFF';f.scout.recovery_departure_steps = 999
    f.runner._contact_recovery_command = lambda *a: (_ for _ in ()).throw(AssertionError('Historical recovery'))
    result, applied = step(f, 'ordinary_escape_beyond_legacy_cap')
    assert result[:2] == (0., .9) and applied.task_progress_allowed
    assert f.scout.recovery_stage == 'BACK_OFF'  # quarantined legacy state not modified/used
    for value in (-1000., 1000.):
        f = Fixture();f.scout.recovery_translation_m = value;f.scout.recovery_rotation_rad = value
        f.scout.recovery_stage = 'VERIFY';f.scout.recovery_steps_remaining = int(value)
        f.runner.env.robot_list[0].collision_flag = value > 0
        f.runner.env.robot_list[0].stop_flag = value < 0
        result, applied = step(f, 'legacy_truth_poison_' + str(value), 'front')
        assert result[:2] == (-.22, 0.) and applied.reason == 'OBSERVED_CLEAR_REVERSE'
    # Public values are scalar/enum/dataclass/tuple trees, with no owner/callback route.
    def closed(value):
        if value is None or isinstance(value, (str, int, float, bool)): return
        if isinstance(value, tuple):
            for child in value: closed(child)
            return
        assert is_dataclass(value) and value.__dataclass_params__.frozen and not hasattr(value, '__dict__')
        for field in fields(value): closed(getattr(value, field.name))
    closed(f.runtime._receipts[0][1]);closed(f.runtime._receipts[0][3])
    checks['local_packet_transitive_capability_closed'] = True
    class ForbiddenTruth:
        def __getattribute__(self, name):
            raise AssertionError('Controller inspected simulator/validation truth: ' + name)
    class ClockOnly:
        def __init__(self, now): self.time, self.step_time = now, .1
        def __getattr__(self, name):
            raise AssertionError('Controller inspected environment capability: ' + name)
    poisoned_results = []
    for field in ('global_x', 'global_y', 'global_heading', 'collision', 'stop_flag',
                  'actual_displacement', 'actual_yaw', 'validation_record', 'world_geometry', 'robot_list'):
        f = Fixture()
        f.runner.env = ClockOnly(5.)
        setattr(f.runner.env, field, ForbiddenTruth())
        f.scout.previous_pose = ForbiddenTruth()
        # Pose is intentionally excluded by the certified Stage 3 fingerprint.
        # Inspect guard/application values directly: serializing the poisoned
        # independent validation sink is forbidden in this decision-only test.
        result = f.step('front')
        applied = f.runtime._receipts[0][3]
        assert result[:3] == (-.22, 0., 'TASK_VETO')
        poisoned_results.append(asdict(applied))
        checks['truth_capability_poison_' + field] = True
    assert all(v == poisoned_results[0] for v in poisoned_results)
    checks['identical_local_packet_identical_decision_under_truth_poison'] = True
    f = Fixture();step(f, 'depletion_entry', 'front')
    f.scout.internal_energy = 0.
    f.runner._environment_accounting().mandatory_depletion(0)
    result, applied = step(f, 'depleted_actuator_inhibit')
    assert result[:2] == (0., 0.) and applied.command == Command()
    assert f.scout.phase == 'DEPLETED' and f.guard._core.previous_command == Command()
    assert not f.runner._environment_accounting().motion_permitted(0)
    f.scout.phase = 'RETURN_HOME';f.scout.carried_harvest_energy = 1.
    f.runner._environment_accounting().mandatory_depletion(0)
    assert f.scout.phase == 'RETURN_HOME'  # historical payload-at-Home exception
    checks['environment_payload_at_home_exception_preserved'] = True
    return dict(classification='NOT_RESEARCH_DATA; STAGE4_INTEGRATED_LOCAL_FIXTURES',
                checks=checks, pass_count=len(checks), fail_count=0, rows=rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser();p.add_argument('--enable-prototype', action='store_true', required=True)
    p.add_argument('--output', type=Path, required=True);a = p.parse_args()
    result = run();a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(result['pass_count'], 'integrated checks PASS')
