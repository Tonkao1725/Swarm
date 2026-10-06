"""Focused Stage 2 golden tests, including the actual dispatcher boundary."""
from pathlib import Path
from types import SimpleNamespace
from dataclasses import fields,replace,FrozenInstanceError
import hashlib,json,math,random,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/swarm_simulate'))
from swarm_baseline import BaselineSwarmRunner,ScoutState
from energy_sensor import EnergyEndpoint
from motion_types import RobotPose
from environment_accounting import EnvironmentAccounting
from accounting_types import AccountingRequest
from validate_gate1_stage0_stage1 import plain


def fixture(enabled=True,*,rate=.5,payload=0.,detected=True,observed='SOURCE',bound='SOURCE',exists=True):
    r=BaselineSwarmRunner.__new__(BaselineSwarmRunner)
    r.env=SimpleNamespace(time=5.,step_time=.1)
    reading=SimpleNamespace(detected=detected,endpoint_id=observed,guidance_active=False,
                            strongest_direction='NONE',solar_max=.5)
    r.energy_sensor=SimpleNamespace(endpoints=(EnergyEndpoint('SOURCE',1.,1.,rate),) if exists else (),
                                   read=lambda *args:reading)
    s=ScoutState(scout_id=0,rng=random.Random(7),phase='HARVEST',harvest_resource_id=bound,
                 carried_harvest_energy=payload,internal_energy=2.,minimum_internal_energy=2.)
    r.scouts=[s];r.development_task_observation=enabled;r.development_environment_accounting=enabled
    r.harvest_payload_target=1.;r.internal_energy_capacity=3.;r.energy_cost_per_encoder_distance=.01
    r.nest_energy=0.;r.gross_delivered_energy=0.;r.total_nest_withdrawal=0.
    r.nest_energy_target=6;r.mission_mode='research';r.trip_count=3;r.duration_s=2.
    r.home_signal_threshold=-60.;r.home_region_radius_m=.5
    r._nest_beacon=SimpleNamespace(nest_x_m=1.,nest_y_m=1.,sample=lambda pose:-40.)
    r._home_confirmed_for_scout=lambda scout_id:True
    snapshot=SimpleNamespace(sequence=1,sim_time_s=5.,pose=RobotPose(1.,1.,0.),
        front_m=1.,left_m=1.,right_m=1.,front_valid=True,left_valid=True,right_valid=True)
    sensor=SimpleNamespace(robot_id=0,read=lambda:snapshot,ray_distance=lambda angle:(1.,0.,True,True))
    return r,s,sensor


def run():
    checks={};rows=[]
    for name,kw in [('active',{}),('complete',{'payload':.98}),('loss',{'detected':False}),
                     ('retarget',{'observed':'OTHER'}),('missing_source',{'exists':False}),
                     ('identity_mismatch',{'bound':'OTHER'}),('different_rate',{'rate':.7})]:
        r,s,sensor=fixture(False,**kw);expected=r._command_for(s,sensor)
        expected_state=plain(s)
        r,s,sensor=fixture(True,**kw);actual=r._command_for(s,sensor)
        assert actual[:3]==expected[:3] and plain(s)==expected_state,name
        rows.append(dict(case=name,expected_command=expected[:3],actual_command=actual[:3],state=plain(s)))
        checks['historical_harvest_'+name]=True
    r,s,_=fixture();service=EnvironmentAccounting(r)
    for moved,yaw in [(.22,.9),(0.,-.9),(.1,0.)]:
        before=s.internal_energy;minimum=s.minimum_internal_energy
        ack=service.charge(0,moved,yaw)
        expected=.01*(moved+.07*abs(yaw))
        assert ack.before==before and ack.consumed==expected
        assert s.internal_energy==max(0.,before-expected)
        assert s.minimum_internal_energy==min(minimum,s.internal_energy)
    checks['physical_energy_exact_formula_and_minimum']=True
    s.internal_energy=0.;s.phase='RETURN_HOME';s.carried_harvest_energy=1.
    service.mandatory_depletion(0);assert s.phase=='RETURN_HOME'
    r._home_confirmed_for_scout=lambda scout_id:False
    service.mandatory_depletion(0);assert s.phase=='DEPLETED' and s.depleted
    checks['payload_at_home_depletion_exception']=True
    r._home_confirmed_for_scout=lambda scout_id:True;r.nest_energy=1.
    assert service.can_restore(0) and not service.all_depleted()
    ack=service.withdraw(0,restoration=True)
    assert (ack.before,ack.amount,ack.after)==(1.,1.,0.)
    assert s.internal_energy==1. and not s.depleted and s.phase=='EXPLORE'
    assert r.total_nest_withdrawal==s.nest_withdrawn_energy==1.
    checks['home_recharge_withdrawal_restart_conservation']=True
    s.phase='DELIVER';s.carried_harvest_energy=1.;s.trip_id=3
    r.mission_mode='trip_limited'
    ack=service.task_request(AccountingRequest(0,'RELEASE_PAYLOAD'))
    assert ack.trip_complete and s.carried_harvest_energy==0. and s.last_delivered_energy==1.
    credit=service.credit_delivery(0);assert credit.amount==1. and r.gross_delivered_energy==1.
    checks['delivery_and_trip_limit_authority']=True
    r.mission_mode='research';r.nest_energy_target=1
    assert service.target_reached()
    before=(r.nest_energy,s.internal_energy,r.total_nest_withdrawal)
    assert service.withdraw(0).amount==0.
    assert before==(r.nest_energy,s.internal_energy,r.total_nest_withdrawal)
    checks['target_absorbing_no_withdrawal']=True
    s.phase='DEPLETED';s.internal_energy=0.;r.nest_energy=0.
    assert service.all_depleted()
    checks['all_depleted_with_no_restoration']=True
    assert service.maximum_steps()==20
    checks['time_limit_step_budget']=True
    # Cache authoritative raw evidence privately, then poison task-side handles.
    r,s,sensor=fixture();service=r._environment_accounting()
    packet=service.observe(0,sensor)
    class Poison:
        def __getattribute__(self,name):raise AssertionError('Raw task capability access: '+name)
    r.energy_sensor=Poison();r.env=SimpleNamespace(time=5.)
    r._synthesize_task_observation=lambda backend:packet
    result=r._command_for(s,Poison())
    assert result[:3]==(0.,0.,'HARVEST_ACTIVE') and s.carried_harvest_energy==.05
    checks['real_harvest_dispatch_poisoned_registry_and_environment']=True
    rr,ss,raw=fixture(detected=False)
    owner=rr._environment_accounting();observed_packet=owner.observe(0,raw)
    forged=replace(observed_packet,light=replace(observed_packet.light,detected=True))
    rr._synthesize_task_observation=lambda backend:forged
    assert rr._command_for(ss,raw)[:3]==(0.,0.,'HARVEST_PAUSED')
    assert ss.carried_harvest_energy==0.
    checks['controller_detected_flag_cannot_override_authoritative_eligibility']=True
    request=AccountingRequest(0,'HARVEST','SOURCE')
    ack=service.task_request(request)
    for obj in (request,ack):
        assert all(type(getattr(obj,f.name)) in (str,int,float,bool,type(None)) for f in fields(obj))
        try:setattr(obj,fields(obj)[0].name,None)
        except (FrozenInstanceError,AttributeError):pass
        else:raise AssertionError('mutable boundary')
    checks['scalar_immutable_request_ack_no_capability']=True
    # A forged acquisition request cannot override the environment binding.
    before=plain(s);ack=service.task_request(AccountingRequest(0,'HARVEST','FORGED'))
    assert not ack.applied and plain(s)==before
    checks['source_identity_authority_cannot_be_overridden']=True
    for bad in [AccountingRequest(-1,'HARVEST'),AccountingRequest(0,object()),
                AccountingRequest(0,'HARVEST',object())]:
        try:service.task_request(bad)
        except TypeError:pass
        else:raise AssertionError('A non-scalar or invalid request crossed the boundary')
    checks['invalid_request_has_no_unrestricted_capability']=True
    trace_path=ROOT/'results/gate1_stage2_v1/stage201.json'
    trace=json.loads(trace_path.read_text())
    tied=next(c for c in trace if c['case']['name']=='source_tie')
    acquired=[f['after']['harvest_resource_id'] for f in tied['frames']
              if f['command'][2]=='RESOURCE_LIGHT_DETECTED']
    assert acquired==['FIRST']
    checks['real_colocated_source_first_tie_and_acquisition_identity']=True
    delivered=next(c for c in trace if c['case']['name']=='harvest_delivery')
    assert any(f['command']==[0.,0.,'NEST_REACHED'] for f in delivered['frames'])
    assert all(f['command'][:2]==[0.,0.] for f in delivered['frames'] if f['command'][2]=='DELIVER')
    checks['real_home_arrival_zero_command_delivery_timing']=True
    return dict(classification='NOT_RESEARCH_DATA; STAGE2_GOLDEN_ACCOUNTING',checks=checks,rows=rows)


if __name__=='__main__':
    result=run();path=ROOT/'results/gate1_stage2_v1/golden.json'
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(len(result['checks']),'golden checks PASS')
