"""AST inventory plus scoped dependency/consumer assertions; no runtime edits."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def run():
    paths = ['src/swarm_simulate/c2_working_memory.py', 'src/swarm_simulate/wm_motion_boundary.py',
             'src/swarm_simulate/wm_motion_sim.py', 'src/swarm_simulate/swarm_baseline.py']
    inventory, checks = [], {}
    for path in paths:
        source = (ROOT / path).read_text(encoding='utf8'); tree = ast.parse(source)
        for function in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            for node in ast.walk(function):
                if not isinstance(node, (ast.Attribute, ast.Call)):
                    continue
                text = ast.unparse(node)
                if not any(t in text for t in ('working_memory', 'memory.', '_pose', 'moved', 'heading_delta',
                                                'em_odom', 'trip_distance', 'registry', 'geometry', '_state', 'robot_list')) and not path.endswith('c2_working_memory.py'):
                    continue
                if path.endswith('wm_motion_sim.py'):
                    category = 'PRIVATE_INTERVAL_COMPOSER; clock/ownership or local sensor; logging sink'
                elif path.endswith(('c2_working_memory.py', 'wm_motion_boundary.py')):
                    category = 'LOCAL_VALUE_ONLY; historical scalar API rejects Stage5 local mode'
                elif function.name == 'run':
                    if '_wm_motion_runtime.consume' in text:
                        category = 'STAGE5_LOCAL_WM_VALUE_BOUNDARY'
                    elif 'update_executed_motion' in text:
                        category = 'HISTORICAL_DEFAULT_OFF_WM_GT; Stage5 branch excludes it'
                    elif any(t in text for t in ('em_odom', 'em_shortcut', 'trip_distance')):
                        category = 'STAGE6_REMAINING_EM_OR_TRIP_QUALITY_GT; not migrated'
                    elif any(t in text for t in ('pose', '_pose', 'robot_list')):
                        category = 'PHYSICS_ACCOUNTING_METRICS_OR_DEFAULT_PATH; never Stage5 WM source'
                    else:
                        category = 'WM_LIFECYCLE_PUBLICATION_OR_LOG; see validity gates and canonical Home lifecycle'
                elif function.name in ('_return_command', '_em_guided_explore_command'):
                    category = 'VALIDITY_GATED_LOCAL_WM_NAVIGATION; persistent EM remains Stage6'
                else:
                    category = 'OTHER_EXISTING_OWNER; no new Stage5 local integration'
                inventory.append(dict(path=path, function=function.name, line=node.lineno,
                                      expression=text, classification=category))
        if path.endswith(('c2_working_memory.py', 'wm_motion_boundary.py')):
            imports = [ast.unparse(n) for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
            checks[path + '_no_environment_dependency'] = not any(
                t in ' '.join(imports) for t in ('irsim', 'swarm_baseline', 'wm_motion_sim', 'environment_accounting', 'sensor_recovery_sim'))
        if path.endswith('swarm_baseline.py'):
            funcs = {n.name:n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
            for name in ('_return_command', '_em_guided_explore_command'):
                tokens = [ast.unparse(n) for n in ast.walk(funcs[name]) if isinstance(n, ast.Attribute)]
                checks[name + '_no_pose_or_physics_input'] = not any(
                    t in ' '.join(tokens) for t in ('_pose', 'previous_pose', 'robot_list', 'trip_distance_m', 'em_odom'))
                checks[name + '_validity_gated'] = 'memory.is_valid' in ast.unparse(funcs[name])
            run = funcs['run']
            local = [n for n in ast.walk(run) if isinstance(n, ast.If) and
                     "development_wm_local_motion" in ast.unparse(n.test) and
                     '_wm_motion_runtime.consume' in '\n'.join(ast.unparse(x) for x in n.body)]
            checks['exclusive_local_wm_source'] = len(local) == 1 and '_wm_motion_runtime.consume(scout)' in ast.unparse(local[0].body[0])
            checks['local_wm_branch_has_no_truth_motion'] = not any(t in ast.unparse(local[0].body[0])
                                                                  for t in ('moved', 'heading_delta', '_pose'))
            checks['harvest_snapshot_validity_gated'] = 'scout.working_memory.is_valid' in ast.unparse(run)
        if path.endswith('wm_motion_boundary.py'):
            checks['immutable_motion_sample_has_body_contract'] = 'body: BodyMotion' in source
            checks['no_condition_selection_in_motion_boundary'] = not any(t in source for t in
                ('experience', 'exchange', 'AIH', 'C1', 'C2', 'C3', 'condition'))
    assert all(checks.values()), checks
    return dict(checks=checks, pass_count=len(checks), fail_count=0, inventory=inventory,
        source_sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths},
        runtime_flow=['private prototype body-flow/gyro synthesis', 'immutable MotionSample with frozen BodyMotion',
                      'value-only interval certification', 'signed WM pre-heading integration',
                      'validity-gated Return/live-WM consumers'],
        residual_truth=['Historical opt-in-OFF WM scalar producer', 'Physics/accounting/collision and metrics',
                        'Stage6 persistent EM odometry, shortcut travelled distance and trip quality',
                        'Private Category C sensor synthesis; not physical hardware'])


if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    result=run(); a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2,sort_keys=True),encoding='utf8')
    print(result['pass_count'], 'information-flow checks PASS')
