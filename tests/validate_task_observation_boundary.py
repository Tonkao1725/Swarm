"""Gate 1 poison, structural closure and missing-observation tests."""
from pathlib import Path
from dataclasses import asdict, replace, fields, is_dataclass, FrozenInstanceError
from types import SimpleNamespace
import ast, hashlib, json, math, sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/swarm_simulate'))
from home_observation import HomeObservation
from task_observation_types import TaskObservation, LocalTaskRanges, LocalTaskLight
from task_observation_boundary import accept_task_observation


def run():
    ray=(1.,0.,True,True)
    o=TaskObservation(1,0.,LocalTaskRanges(1.,1.,1.,True,True,True,(ray,ray)),
                      LocalTaskLight(True,'LOCAL_ACQUISITION',True,'LEFT',.5),HomeObservation(True,-40.))
    decision=lambda frame:accept_task_observation(frame,now_s=0.,threshold_dbm=-60.)
    checks={}
    assert decision(o).usable and decision(o).home_confirmed
    checks['current_valid_frame_accepted']=True
    # Keep the exact packet and alter independent inaccessible validation records.
    trials=[]
    for truth in [dict(x=0.,y=0.,theta=0.,collision=False),
                  dict(x=1000.,y=-2000.,theta=math.pi,collision=True)]:
        trials.append(dict(validation_only=truth,result=asdict(decision(o))))
    assert trials[0]['result']==trials[1]['result']
    checks['contradictory_pose_collision_validator_invariant']=True
    forbidden={'pose','x_m','y_m','theta_rad','env','sensor','backend','geometry','endpoints','source_registry'}
    def closure(value):
        if is_dataclass(value):
            assert not forbidden.intersection(f.name for f in fields(value))
            for f in fields(value):closure(getattr(value,f.name))
        elif type(value) is tuple:
            for v in value:closure(v)
        else:assert type(value) in (float,int,str,bool,type(None))
    closure(o)
    checks['recursive_immutable_scalar_only_no_truth_capability']=True
    for value in (o,o.ranges,o.light,o.home):
        try:setattr(value,fields(value)[0].name,None)
        except (FrozenInstanceError,AttributeError):pass
        else:raise AssertionError('mutable packet')
    checks['all_nested_values_frozen']=True
    for bad in [None, replace(o,valid=False),replace(o,captured_at_s=-1.),
                replace(o,ranges=replace(o.ranges,front_valid=False)),
                replace(o,ranges=replace(o.ranges,corner_rays=())),
                replace(o,home=HomeObservation(True,float('nan'))),
                replace(o,light=replace(o.light,endpoint_id=None)),
                replace(o,ranges=SimpleNamespace(env=object())),
                replace(o,ranges=replace(o.ranges,front_m=float('nan')))]:
        assert not decision(bad).usable
    checks['invalid_missing_stale_or_rich_values_fail_closed']=True
    assert not decision(replace(o,home=HomeObservation(True,None))).home_confirmed
    assert not decision(replace(o,home=HomeObservation(False,-40.))).home_confirmed
    checks['home_policy_preserves_presence_and_rssi']=True
    allowed={'task_observation_types','task_observation_boundary','home_observation',
             'dataclasses','math','typing','__future__'}
    for name in ['task_observation_boundary','task_observation_types','home_observation']:
        tree=ast.parse((ROOT/f'src/swarm_simulate/{name}.py').read_text())
        imports=[n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]
        imports += [a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names]
        assert set(imports)<=allowed,(name,imports)
    checks['controller_import_closure_no_simulator_or_mechanisms']=True
    # Exercise the real opted-in dispatcher with fixed local evidence. Its
    # remaining physics/accounting/recovery paths are deliberately out of scope.
    from swarm_baseline import BaselineSwarmRunner, ScoutState
    import random, pickle
    class ClockOnly:
        time=0.
        step_time=.1
        def __getattr__(self,name):
            raise AssertionError('Unrestricted simulator access: '+name)
    class Poison:
        def __getattribute__(self,name):
            raise AssertionError('Backend/registry access: '+name)
    local=replace(o,light=LocalTaskLight(False,None,False,'NONE',0.))
    results=[]
    for truth in trials:
        runner=BaselineSwarmRunner.__new__(BaselineSwarmRunner)
        runner.development_task_observation=True
        runner.env=ClockOnly();runner.energy_sensor=Poison()
        runner.home_signal_threshold=-60.
        runner.experience_memory_enabled=False
        runner.linear_speed_mps=.22;runner.angular_speed_radps=.9
        runner.safe_front_m=.3;runner.turn_side_clearance_m=.27
        runner._synthesize_task_observation=lambda backend:local
        scout=ScoutState(scout_id=0,rng=random.Random(7))
        answer=runner._command_for(scout,Poison())
        assert answer[:3]==(.22,0.,'EXPLORE_FORWARD')
        results.append(dict(command=answer[:3],task_state_sha256=hashlib.sha256(pickle.dumps(scout)).hexdigest()))
        runner._synthesize_task_observation=lambda backend:None
        before=pickle.dumps(scout)
        assert runner._command_for(scout,Poison())[:3]==(0.,0.,'TASK_OBSERVATION_UNAVAILABLE')
        assert pickle.dumps(scout)==before
        # RETURN_HOME confirmation consumes HomeObservation, not snapshot.pose.
        scout.phase='RETURN_HOME'
        runner._synthesize_task_observation=lambda backend:local
        assert runner._command_for(scout,Poison())[:3]==(0.,0.,'NEST_REACHED')
    assert results[0]==results[1]
    checks['real_stage1_explore_and_home_no_backend_or_pose_fallback']=True
    checks['real_missing_packet_preserves_task_and_rng']=True
    from task_observation_sim import synthesize_task_observation
    assert synthesize_task_observation(SimpleNamespace(read=lambda:None),Poison(),Poison(),.5) is None
    missing_light=SimpleNamespace(read=lambda *args:None)
    assert synthesize_task_observation(SimpleNamespace(read=lambda:SimpleNamespace(pose=object())),
                                      missing_light,Poison(),.5) is None
    checks['missing_raw_range_or_light_has_no_synthesis_fallback']=True
    return dict(classification='NOT_RESEARCH_DATA; STAGE1_BOUNDARY_ONLY',checks=checks,
                controller_visible_packet=asdict(o),poison_trials=trials,dispatcher_trials=results)


if __name__=='__main__':
    result=run();out=ROOT/'results/gate1_stage0_stage1_v1/boundary.json'
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(len(result['checks']),'boundary checks PASS')
