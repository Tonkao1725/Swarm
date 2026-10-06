"""Stage 4 pre-integration falsification; never patches the frozen guard.

Exit 1 means the documented unconditional zero reset handoff was falsified.
This is a local-contract fixture, not a BaselineSwarmRunner physics episode.
"""
import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from shapely.geometry import LineString
from local_clearance_provider import LocalGridClearanceProvider
from local_clearance_sim import PrototypeLocalAreaOccupancySensorV1, PrototypeLocalPlanarContactSensorV1
from sensor_recovery_guard import DevelopmentRecoveryGuard
from sensor_recovery_types import BodyMotion, Command, LocalObservation, RecoveryStatus, TemporalAuthorization


def run():
    commands = (Command(.22, 0.), Command(-.22, 0.), Command(0., .9), Command(0., -.9))
    provider = LocalGridClearanceProvider()
    empty = PrototypeLocalAreaOccupancySensorV1().synthesize_local(
        [], 0, static_scene_declared=True, captured_at_s=0., static_valid_until_s=20.)
    surfaces = {}
    for side, x in (('front', .25), ('rear', -.25)):
        surfaces[side] = PrototypeLocalPlanarContactSensorV1().read_fixture(
            [LineString([(x, -.6), (x, .6)])], [], 0,
            captured_at_s=0., static_valid_until_s=20.)

    def packet(sequence, now, scene='clear', body=BodyMotion(0., 0., 0.)):
        grid = replace(empty, sequence=sequence, captured_at_s=now)
        contact = None
        beams = [2.] * 8
        if scene in surfaces:
            contact = replace(surfaces[scene], sequence=sequence, residual_grid=grid)
            beams[0 if scene == 'front' else 4] = 0.
        temporal = TemporalAuthorization(now, now, 0., .1, 20., 0.)
        assessments = tuple(provider.assess(grid, c, .1, temporal=temporal, contact=contact)
                            for c in commands)
        return LocalObservation(sequence, .1, body, contact is not None, True,
                                tuple(beams), False, assessments, now)

    rows, checks = [], {}
    for terminal_kind in ('FAILED', 'COMPLETED'):
        for scene in ('clear', 'front', 'rear'):
            guard = DevelopmentRecoveryGuard()
            sequence, now = 1, 0.
            if terminal_kind == 'FAILED':
                terminal = guard.decide(packet(sequence, now), Command(.23, 0.), now_s=now)
            else:
                # Prescribed local flow/gyro measurements after each authorized command.
                # No simulator pose/displacement or validator result enters the guard.
                previous = Command()
                initialization = []
                for tick in range(40):
                    sequence, now = tick + 1, tick * .1
                    body = BodyMotion(previous.linear_mps * .1, 0., previous.angular_radps * .1)
                    obs = packet(sequence, now, 'front' if tick == 0 else 'clear', body)
                    decision = guard.decide(obs, commands[0], now_s=now)
                    terminal = guard.authorize_application(decision, obs, now)
                    initialization.append(asdict(terminal))
                    previous = terminal.command
                    if terminal.status in (RecoveryStatus.COMPLETED, RecoveryStatus.FAILED):
                        break
                assert terminal.status == RecoveryStatus.COMPLETED, initialization
            assert terminal.status.value == terminal_kind
            assert terminal.command == Command() and not terminal.task_progress_allowed
            guard.reset(terminal.episode_id)
            sequence, now = sequence + 1, now + .1
            obs = packet(sequence, now, scene)
            decision = guard.decide(obs, commands[0], now_s=now)
            applied = guard.authorize_application(decision, obs, now)
            handoff_ok = (applied.command == Command()
                          and applied.status == RecoveryStatus.PASS_THROUGH
                          and applied.reason == 'RESET_HANDOFF'
                          and not applied.task_progress_allowed)
            name = terminal_kind.lower() + '_reset_' + scene
            checks[name] = handoff_ok
            assert not applied.task_progress_allowed
            assert handoff_ok, name
            rows.append(dict(case=name, terminal=asdict(terminal), requested=asdict(commands[0]),
                             observation=asdict(obs), decision=asdict(decision),
                             application_result=asdict(applied),
                             expected=dict(command=asdict(Command()), status='PASS_THROUGH',
                                           reason='RESET_HANDOFF', task_progress_allowed=False),
                             documented_handoff_pass=handoff_ok,
                             simulator_ground_truth=None,
                             provenance='local static planar fixture; no physics episode or ground-truth input'))
    passed = sum(checks.values())
    return dict(classification='NOT_RESEARCH_DATA; PREINTEGRATION_CONTRACT_FALSIFICATION',
                contract='RECOVERY_EPISODE_LIFECYCLE_V1.md:54-55', checks=checks,
                pass_count=passed, fail_count=len(checks)-passed, cases=rows,
                verdict='BLOCKED' if passed != len(checks) else 'PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--enable-prototype', action='store_true', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('verdict', 'pass_count', 'fail_count')}))
    sys.exit(1 if result['fail_count'] else 0)
