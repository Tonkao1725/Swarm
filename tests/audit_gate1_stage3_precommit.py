"""Read-only Stage 3 mutation/capability characterization; no runtime edits.

These witnesses characterize the accepted Stage 2 implementation. They are
not tests of an implemented Stage 3 transaction boundary.
"""
from pathlib import Path
from types import SimpleNamespace
import ast
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from validate_environment_accounting import fixture
from validate_gate1_stage0_stage1 import plain


def run():
    checks = {}
    witnesses = []
    # The immutable observation does not provide a recovery latch capability.
    r, s, sensor = fixture()
    packet = r._synthesize_task_observation(sensor)
    r._synthesize_task_observation = lambda _: packet
    s.phase = 'EXPLORE'
    s.recovery_stage = 'BACK_OFF'
    s.recovery_steps_remaining = 2
    r.linear_speed_mps = .22
    r.bypass_departure_step_count = 8
    before = plain(s)
    try:
        r._command_for(s, None)
    except AttributeError as exc:
        assert 'robot_list' in str(exc)
        assert plain(s) == before
        checks['recovery_requires_backend_latch_capability'] = True
        witnesses.append({'case': 'clock_only_environment', 'exception': str(exc),
                          'task_unchanged_before_backend_failure': True})
    else:
        raise AssertionError('Expected backend dependency not observed')
    robot = SimpleNamespace(stop_flag=True, collision_flag=True)
    r.env.robot_list = [robot]
    command = r._command_for(s, None)
    assert command[:3] == (-.22, 0., 'CONTACT_RECOVERY_BACK_OFF')
    assert not robot.stop_flag and not robot.collision_flag
    assert s.recovery_steps_remaining == 1
    checks['latches_and_task_mutate_before_command_returns'] = True
    witnesses.append({'case': 'historical_recovery', 'command': command[:3],
                      'latches_before': [True, True], 'latches_after': [False, False],
                      'steps_before': 2, 'steps_after': 1})
    # HARVEST is also immediate: a call-and-then-veto wrapper is invalid.
    r, s, sensor = fixture()
    before = plain(s)
    command = r._command_for(s, sensor)
    assert command[2] == 'HARVEST_ACTIVE'
    assert s.carried_harvest_energy == .05 and s.harvest_elapsed_s == .1
    checks['dispatch_then_veto_cannot_undo_authoritative_harvest'] = True
    witnesses.append({'case': 'historical_harvest', 'command': command[:3],
                      'payload_before': before['carried_harvest_energy'],
                      'payload_after': s.carried_harvest_energy,
                      'elapsed_before': before['harvest_elapsed_s'],
                      'elapsed_after': s.harvest_elapsed_s})
    source = ROOT / 'src/swarm_simulate/swarm_baseline.py'
    tree = ast.parse(source.read_text(encoding='utf-8-sig'))
    helpers = {'_command_for', '_explore_command', '_return_command',
               '_em_guided_explore_command', '_start_turn', '_continue_turn',
               '_clear_escape', '_obstacle_escape_command', '_begin_clear_side_turn',
               '_contact_recovery_command', '_forward_body_clearance_safe'}
    inventory = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef) or node.name not in helpers:
            continue
        rows = []
        for item in ast.walk(node):
            if isinstance(item, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
                code = ast.unparse(item)
                category = 'D' if 'robot.stop_flag' in code or 'robot.collision_flag' in code else 'A'
                if not any(k in code for k in ('scout.', 'em.', 'memory.', 'robot.')):
                    category = 'local temporary'
                rows.append({'line': item.lineno, 'category': category, 'code': code})
            elif isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute):
                if item.func.attr in {'append', 'add', 'pop_if_reached', 'skip_unreachable',
                                      'commit_reach', 'abandon_replay', 'random', '_task_accounting_request'}:
                    rows.append({'line': item.lineno,
                                 'category': 'B gated by A' if item.func.attr == '_task_accounting_request' else 'A',
                                 'code': ast.unparse(item)})
        inventory[node.name] = rows
    assert set(inventory) == helpers
    checks['all_dispatch_helpers_inventoried'] = True
    return {'classification': 'Stage 2 characterization, NOT Stage 3 acceptance',
            'checks': checks, 'witnesses': witnesses, 'mutation_inventory': inventory,
            'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}


if __name__ == '__main__':
    result = run()
    output = ROOT / 'results/gate1_stage3_v1/precommit_characterization.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding='utf8')
    print(len(result['checks']), 'characterization checks PASS (not Stage 3 certification)')
