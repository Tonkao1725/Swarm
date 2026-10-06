"""Stage 3 veto through the actual batched physics/accounting loop."""
from pathlib import Path
import json
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from validate_gate1_stage0_stage1 import CASES, run_case
import swarm_baseline


if __name__ == '__main__':
    historical = swarm_baseline.BaselineSwarmRunner
    checks, traces = {}, []
    for phase in ('EXPLORE', 'HARVEST', 'RETURN_HOME', 'DELIVER'):
        requests = []
        def build(**kw):
            kw['development_environment_accounting'] = True
            kw['development_task_transactions'] = True
            runner = historical(**kw)
            def veto(request):
                requests.append(dict(token=request.token, scout_id=request.scout_id,
                                     command=request.command, sequence=request.observation_sequence))
                return False
            runner._development_task_authorization = veto
            for scout in runner.scouts:
                scout.phase = phase
                if phase != 'EXPLORE':
                    scout.harvest_resource_id = 'HOME'
                    scout.carried_harvest_energy = .98
            return runner
        swarm_baseline.BaselineSwarmRunner = build
        case = dict(CASES[1], name='veto_' + phase.lower(), duration_s=.4)
        trace = run_case(case, ROOT / 'results/gate1_stage3_v1/runtime_veto' / case['name'], True)
        assert trace['physics'][-1]['time_s'] >= .4
        assert all(frame['command'] == [0., 0., 'TASK_VETO'] and frame['before'] == frame['after']
                   for frame in trace['frames']), phase
        assert all(all(cmd == [0., 0.] for cmd in step['commands']) for step in trace['physics'])
        assert all(s['phase'] == phase and s['delivery_count'] == 0 and s['collection_count'] == 0
                   and s['harvest_elapsed_s'] == 0. for s in trace['final'])
        assert not any('DELIVERY_TO_NEST' in csv or 'HARVEST_COMPLETE' in csv
                       or 'NEST_ENERGY_WITHDRAWAL' in csv for name, csv in trace['csv'].items()
                       if name in ('swarm_events.csv', 'nest_energy_timeline.csv'))
        checks['veto_' + phase + '_keeps_task_advances_physics'] = True
        traces.append(dict(phase=phase, authorization_requests=requests, trace=trace))
    # Independent test-side imposed body motion, analogous to an external
    # displacement while a task is suspended. This is an accounting witness,
    # not a claim about the simulator's collision/push mechanics.
    def external_motion_build(**kw):
        kw['development_environment_accounting'] = True
        kw['development_task_transactions'] = True
        runner = historical(**kw)
        runner._development_task_authorization = lambda _: False
        step = runner.env.step
        def impose(commands, **kwargs):
            result = step(commands, **kwargs)
            runner.env.robot_list[0]._state[0, 0] += .01
            runner.env.robot_list[0]._state[2, 0] += .02
            return result
        runner.env.step = impose
        return runner
    swarm_baseline.BaselineSwarmRunner = external_motion_build
    case = dict(CASES[5], name='veto_external_motion', duration_s=.4)
    trace = run_case(case, ROOT / 'results/gate1_stage3_v1/runtime_veto' / case['name'], True)
    scout = trace['final'][0]
    assert scout['internal_energy'] < case['energy'] and scout['distance_m'] > 0.
    assert scout['trip_distance_m'] == 0.
    assert all(scout['working_memory'][k] == 0. for k in ('x_m', 'y_m', 'heading_rad'))
    assert all(scout[k] == 0. for k in ('em_odom_x_m', 'em_odom_y_m', 'em_odom_heading_rad'))
    assert all(f['before'] == f['after'] and f['command'][2] == 'TASK_VETO' for f in trace['frames'])
    checks['external_body_motion_charges_energy_without_task_memory_progress'] = True
    traces.append(dict(phase='EXTERNAL_TEST_IMPULSE', trace=trace))
    output = ROOT / 'results/gate1_stage3_v1/runtime_veto.json'
    output.write_text(json.dumps(dict(checks=checks, traces=traces), indent=2), encoding='utf8')
    print(len(checks), 'runtime veto checks PASS')
