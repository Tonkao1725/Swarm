"""Narrow reset lifecycle certification; only immutable local fixture inputs."""
import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from shapely.geometry import LineString, box
from local_clearance_provider import LocalGridClearanceProvider
from local_clearance_sim import PrototypeLocalAreaOccupancySensorV1, PrototypeLocalPlanarContactSensorV1
from sensor_recovery_guard import DevelopmentRecoveryGuard
from sensor_recovery_types import BodyMotion, CellObservation, Command, LocalObservation, RecoveryStatus, TemporalAuthorization


def run():
    forward = Command(.22, 0.)
    commands = (forward, Command(-.22, 0.), Command(0., .9), Command(0., -.9))
    area, provider = PrototypeLocalAreaOccupancySensorV1(), LocalGridClearanceProvider()
    empty = area.synthesize_local([], 0, static_scene_declared=True, captured_at_s=0., static_valid_until_s=30.)
    blocked = area.synthesize_local([box(.29, -.5, .35, .5)], 0,
                                   static_scene_declared=True, captured_at_s=0., static_valid_until_s=30.)
    contacts = {name: PrototypeLocalPlanarContactSensorV1().read_fixture(
        [LineString([(x, -.6), (x, .6)])], [], 0, captured_at_s=0., static_valid_until_s=30.)
        for name, x in (('front', .25), ('rear', -.25))}

    def packet(seq, now, scene='clear', body=BodyMotion(0., 0., 0.)):
        grid = replace(blocked if scene == 'blocked' else empty, sequence=seq, captured_at_s=now)
        if scene == 'unknown':
            grid = replace(grid, cells=(CellObservation.UNKNOWN,) * len(grid.cells))
        if scene == 'occupied':
            grid = replace(grid, cells=(CellObservation.OCCUPIED,) * len(grid.cells))
        contact = None
        beams = [2.] * 8
        if scene in ('front', 'rear', 'unknown_contact'):
            contact = replace(contacts['rear' if scene == 'rear' else 'front'],
                              sequence=seq, residual_grid=grid)
            if scene == 'unknown_contact':
                contact = replace(contact, attribution_valid=False)
            beams[4 if scene == 'rear' else 0] = 0.
        if scene == 'blocked':
            beams[0] = .04
        timing = TemporalAuthorization(now, now, 0., .1, 30., 0.)
        proof = tuple(provider.assess(grid, c, .1, temporal=timing, contact=contact) for c in commands)
        return LocalObservation(seq, .1, body, contact is not None, True, tuple(beams), False, proof, now)

    rows, checks = [], {}
    def record(name, guard, obs, result):
        rows.append(dict(case=name, observation=asdict(obs), result=asdict(result),
                         core=dict(vars(guard._core), previous_command=asdict(guard._core.previous_command)),
                         handoff_pending=guard._handoff, episode_elapsed_s=guard._episode_elapsed_s))

    def reset_fixture(origin):
        guard = DevelopmentRecoveryGuard()
        seq, now = 1, 0.
        if origin == 'FAILED':
            terminal = guard.decide(packet(seq, now), Command(.23, 0.), now_s=now)
        else:
            previous = Command()
            for tick in range(40):
                seq, now = tick + 1, tick * .1
                obs = packet(seq, now, 'front' if tick == 0 else 'clear',
                             BodyMotion(previous.linear_mps * .1, 0., previous.angular_radps * .1))
                terminal = guard.decide(obs, forward, now_s=now)
                terminal = guard.authorize_application(terminal, obs, now)
                previous = terminal.command
                if terminal.status in (RecoveryStatus.COMPLETED, RecoveryStatus.FAILED):
                    break
        assert terminal.status.value == origin
        # Replay before reset remains zero and updates sequence high-water.
        seq, now = seq + 1, now + .1
        replay = guard.decide(packet(seq, now), forward, now_s=now)
        assert replay == terminal and guard.authorize_application(terminal, packet(seq, now), now).command == Command()
        guard.reset(terminal.episode_id)
        assert guard._handoff and guard._core.previous_command == Command()
        return guard, seq, now

    def assert_handoff(guard, obs, now, name):
        result = guard.decide(obs, forward, now_s=now)
        applied = guard.authorize_application(result, obs, now)
        assert result == applied and result.command == Command()
        assert result.status == RecoveryStatus.PASS_THROUGH and result.reason == 'RESET_HANDOFF', (name, result)
        assert not result.task_progress_allowed and not guard._handoff
        assert guard._core.state == 'NORMAL' and guard._core.previous_command == Command()
        assert guard._core.last_sequence == obs.sequence and guard._core.invalid_count == 0
        assert (guard._core.travel_m, guard._core.rotation_rad, guard._core.estimated_forward_m,
                guard._core.estimated_lateral_m, guard._core.estimated_yaw_rad,
                guard._core.stalled_count, guard._core.verify_count, guard._core.elapsed_s) == (0., 0., 0., 0., 0., 0, 0, 0.)
        # Zero receipts are idempotent; replay must never create movement.
        assert guard.authorize_application(result, obs, now).command == Command()
        record(name, guard, obs, result)
        checks[name] = True
        return result

    for origin in ('FAILED', 'COMPLETED'):
        for scene in ('clear', 'front', 'rear', 'blocked'):
            guard, seq, now = reset_fixture(origin)
            seq, now = seq + 1, now + .1
            obs = packet(seq, now, scene, BodyMotion(.02, .01, .09))
            name = origin.lower() + '_handoff_' + scene
            assert_handoff(guard, obs, now, name)
            next_obs = packet(seq + 1, now + .1, scene)
            next_result = guard.decide(next_obs, forward, now_s=now + .1)
            next_result = guard.authorize_application(next_result, next_obs, now + .1)
            if scene == 'clear':
                assert next_result.status == RecoveryStatus.PASS_THROUGH and next_result.task_progress_allowed
                assert next_result.command == forward
                # Nonzero authorization stays consumed-once.
                assert guard.authorize_application(next_result, next_obs, now + .1).command == Command()
            else:
                assert next_result.status == RecoveryStatus.ACTIVE and not next_result.task_progress_allowed
                assert next_result.command == Command(.22 if scene == 'rear' else -.22, 0.)
                assert guard._core.state == 'BACK_OFF' and guard._core.travel_m == 0.
            record(name + '_next', guard, next_obs, next_result)
            checks[name + '_next_normal_evaluation'] = True

        for fault in ('invalid_body', 'stale', 'expired', 'replay', 'malformed_coverage',
                      'missing_coverage', 'unknown', 'occupied', 'unknown_contact'):
            guard, seq, now = reset_fixture(origin)
            seq, now = seq + 1, now + .1
            obs = packet(seq, now, fault if fault in ('unknown', 'occupied', 'unknown_contact') else 'clear')
            if fault == 'invalid_body': obs = replace(obs, body=BodyMotion(0., 0., 0., False))
            if fault == 'stale': obs = replace(obs, captured_at_s=now - .1)
            if fault == 'expired':
                obs = replace(obs, clearance_assessments=tuple(replace(a, temporal=replace(
                    a.temporal, valid_until_s=now + .05)) for a in obs.clearance_assessments))
            if fault == 'replay':
                seq -= 1
                obs = packet(seq, now)
            if fault == 'malformed_coverage':
                obs = replace(obs, clearance_assessments=(replace(obs.clearance_assessments[0], required_cells=-1),))
            if fault == 'missing_coverage': obs = replace(obs, clearance_assessments=())
            result = guard.decide(obs, forward, now_s=now)
            assert result.status == RecoveryStatus.ACTIVE and result.command == Command()
            assert not result.task_progress_allowed and guard._handoff
            assert guard._core.previous_command == Command() and guard._core.state == 'NORMAL'
            invalid_fault = fault in ('invalid_body', 'stale', 'replay', 'malformed_coverage', 'missing_coverage')
            assert guard._core.invalid_count == (1 if invalid_fault else 0)
            name = origin.lower() + '_pending_' + fault
            record(name, guard, obs, result)
            checks[name] = True
            seq, now = seq + 1, now + .1
            result = assert_handoff(guard, packet(seq, now, 'front', BodyMotion(.02, .01, .09)), now, name + '_fresh')
            following = packet(seq + 1, now + .1, 'front')
            departure = guard.decide(following, forward, now_s=now + .1)
            departure = guard.authorize_application(departure, following, now + .1)
            assert departure.command == Command(-.22, 0.) and departure.status == RecoveryStatus.ACTIVE
            assert guard._core.state == 'BACK_OFF' and guard._core.travel_m == 0.
            record(name + '_next_departure', guard, following, departure)
            checks[name + '_next_contact_evaluated'] = True
            # Replacing the zero result with a nonzero command is never accepted.
            forged = replace(result, command=forward)
            stopped = guard.authorize_application(forged, packet(seq, now, 'front'), now)
            assert stopped.command == Command() and not stopped.task_progress_allowed
            checks[name + '_forged_nonzero_rejected'] = True

        guard, seq, now = reset_fixture(origin)
        seq, now = seq + 1, now + .1
        stale = replace(packet(seq, now), captured_at_s=now - .1)
        assert guard.decide(stale, forward, now_s=now).command == Command()
        assert guard.decide(stale, forward, now_s=now).command == Command()
        assert guard._handoff and guard._core.invalid_count == 2
        seq, now = seq + 1, now + .1
        assert_handoff(guard, packet(seq, now, body=BodyMotion(.02, .01, .09)), now,
                       origin.lower() + '_two_rejections_one_fresh_handoff')
        # Existing sensing-hold lifecycle still resolves to terminal zero on
        # the following clear frame; it cannot replace the mandatory handoff.
        resolved = guard.decide(packet(seq + 1, now + .1), forward, now_s=now + .1)
        assert resolved.status == RecoveryStatus.COMPLETED and resolved.command == Command()
        assert resolved.reason == 'SENSING_HOLD_RESOLVED' and not resolved.task_progress_allowed
        checks[origin.lower() + '_sensing_hold_resolves_after_handoff'] = True

        guard, seq, now = reset_fixture(origin)
        for i in range(3):
            seq, now = seq + 1, now + .1
            result = guard.decide(replace(packet(seq, now), body=BodyMotion(0., 0., 0., False)), forward, now_s=now)
            assert guard._handoff and guard._core.invalid_count == i + 1
            assert result.status == (RecoveryStatus.FAILED if i == 2 else RecoveryStatus.ACTIVE)
        terminal = result
        seq, now = seq + 1, now + .1
        assert guard.decide(packet(seq, now), forward, now_s=now) == terminal
        checks[origin.lower() + '_three_invalid_terminal_budget_unchanged'] = True
        guard.reset(terminal.episode_id)
        assert_handoff(guard, packet(seq + 1, now + .1), now + .1, origin.lower() + '_retry_after_invalid_terminal')

        guard, seq, now = reset_fixture(origin)
        for i in range(60):
            seq, now = seq + 1, now + .1
            obs = packet(seq, now, 'unknown')
            result = guard.decide(obs, forward, now_s=now)
            assert result.command == Command() and guard._handoff
            if result.status == RecoveryStatus.FAILED: break
        assert result.reason == 'RECOVERY_TIMEOUT' and 5. <= guard._episode_elapsed_s <= 5.1
        record(origin.lower() + '_pending_timeout', guard, obs, result)
        checks[origin.lower() + '_five_second_pending_timeout_unchanged'] = True
    return dict(classification='NOT_RESEARCH_DATA; NARROW_GATE2_RESET_HANDOFF_REPAIR',
                checks=checks, pass_count=sum(checks.values()), fail_count=0, rows=rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--enable-prototype', action='store_true', required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    result = run()
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(result['pass_count'], 'checks PASS')
