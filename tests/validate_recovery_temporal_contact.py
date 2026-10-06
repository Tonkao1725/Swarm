"""Explicit opt-in Gate 2 certification; all validation runs after decisions."""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/swarm_simulate"))


def run():
    from shapely.geometry import LineString
    from local_clearance_sim import PrototypeLocalAreaOccupancySensorV1, PrototypeLocalPlanarContactSensorV1
    from local_clearance_provider import LocalGridClearanceProvider
    from sensor_recovery_types import Command, BodyMotion, LocalObservation, TemporalAuthorization, ClearanceVerdict, RecoveryStatus
    from sensor_recovery_guard import DevelopmentRecoveryGuard
    from sensor_recovery_core import DevelopmentRecovery
    forward, reverse, left, right = Command(.22,0), Command(-.22,0), Command(0,.9), Command(0,-.9)
    commands = (forward,reverse,left,right)
    area = PrototypeLocalAreaOccupancySensorV1()
    empty = area.synthesize_local([], 1, static_scene_declared=True, captured_at_s=0., static_valid_until_s=2.)
    rows, checks = [], {}
    class ScriptedRigidBodySimulator:
        """Independent disturbance fixture; not a physical slip/hardware model."""
        def __init__(self):
            self.pose=(0.,0.,0.)
            self.sensor_previous=self.pose
            self.validator_previous=self.pose
        def execute_script(self, forward_m, lateral_m, yaw_rad):
            x,y,heading=self.pose
            self.pose=(x+forward_m*math.cos(heading)-lateral_m*math.sin(heading),
                       y+forward_m*math.sin(heading)+lateral_m*math.cos(heading),heading+yaw_rad)
        def local_sensor(self):
            x,y,h=self.pose;px,py,ph=self.sensor_previous
            self.sensor_previous=self.pose
            return BodyMotion((x-px)*math.cos(ph)+(y-py)*math.sin(ph),
                              -(x-px)*math.sin(ph)+(y-py)*math.cos(ph),h-ph)
        def validate(self):
            x,y,h=self.pose;px,py,ph=self.validator_previous
            self.validator_previous=self.pose
            return dict(dx_world_m=x-px,dy_world_m=y-py,yaw_rad=h-ph,
                        provenance="scripted rigid-body simulator, independent pose recorder")
    def packet(provider, grid, requested, dt=.1, now=0., contact=None, timing=True, delay=0., captured=None):
        capture = grid.captured_at_s if captured is None else captured
        t = TemporalAuthorization(capture, now, delay, dt, 2., 0.) if timing else None
        assessments = tuple(provider.assess(grid,c,dt,temporal=t,contact=contact) for c in commands)
        return LocalObservation(grid.sequence,dt,BodyMotion(0,0,0),contact is not None,True,(2.,)*8,
                                False,assessments,capture)

    provider = LocalGridClearanceProvider()
    temporal_cases = [
        ("fresh_clear",0.,0.,True,0.,0.,False),
        ("stale_clear",0.,.20,True,0.,.20,False),
        ("excessive_age",0.,.051,True,0.,.051,False),
        ("delayed_application",0.,0.,True,0.,.021,False),
        ("planned_delay_too_large",0.,0.,True,.021,.021,False),
        ("temporal_missing",0.,0.,False,0.,0.,False),
        ("obstacle_changes_after_capture",0.,0.,True,0.,0.,True),
        ("valid_small_application_delay",0.,0.,True,.01,.01,False),
        ("horizon_outlives_observation",0.,0.,True,0.,0.,False),
        ("uncertainty_missing",0.,0.,True,0.,0.,False),
        ("measurement_timestamp_missing",None,0.,True,0.,0.,False),
        ("negative_measurement_age",.01,0.,True,0.,0.,False),
    ]
    for name,capture,now,timing,delay,application,changing in temporal_cases:
        grid = replace(empty,captured_at_s=capture,static_scene_declared=not changing)
        if name=="horizon_outlives_observation": grid=replace(grid,static_valid_until_s=.05)
        o = packet(provider,grid,forward,now=now,timing=timing,delay=delay)
        if name=="uncertainty_missing":
            t=TemporalAuthorization(capture,now,delay,.1,2.,None)
            o=replace(o,clearance_assessments=tuple(provider.assess(grid,c,.1,temporal=t) for c in commands))
        guard=DevelopmentRecoveryGuard()
        decision=guard.decide(o,forward,now_s=now)
        applied=guard.authorize_application(decision,o,application)
        # Independent fixture validity; deliberately changing scenes have no static guarantee.
        time_valid = (capture is not None and timing and not changing
                      and 0 <= application-capture <= .05 and 0 <= application-now <= .02 and delay <= .02
                      and application+.1<=grid.static_valid_until_s and name!="uncertainty_missing")
        expected_move=name in {"fresh_clear","valid_small_application_delay"}
        assert (applied.command != Command()) == expected_move, name
        false_safe=applied.command != Command() and not time_valid
        assert not false_safe
        rows.append(dict(case=name,requested_command=asdict(forward),controller_visible_evidence=asdict(o),
            guard_decision=asdict(decision),application_decision=asdict(applied),application_time_s=application,
            validation_only=dict(temporal_fixture_support=time_valid,obstacle_changes=changing,
                                 after_capture_collision_if_forward=changing),false_safe=false_safe,
            false_block=not expected_move and not changing))
    checks["temporal_matrix_fail_closed"] = True
    # Stale sequence is separate from stale time.
    o=packet(provider,empty,forward)
    guard=DevelopmentRecoveryGuard()
    first=guard.decide(o,forward,now_s=0.)
    stale=guard.decide(o,forward,now_s=.001)
    assert stale.command==Command()
    assert guard.authorize_application(first,o,.001).command==Command()
    checks["stale_sequence_and_replaced_result_application_stop"] = True
    rows.append(dict(case="stale_sequence",requested_command=asdict(forward),controller_visible_evidence=asdict(o),
        guard_decision=asdict(stale),validation_only=dict(fixture_sequence_replayed=True,geometry_clear=True),
        false_safe=False,false_block=True))
    guard=DevelopmentRecoveryGuard()
    issued=guard.decide(o,forward,now_s=0.)
    accepted=guard.authorize_application(issued,o,0.)
    duplicate=guard.authorize_application(issued,o,.001)
    assert accepted.command==forward and duplicate.command==Command()
    checks["single_use_command_authorization"] = True
    rows.append(dict(case="duplicate_application",requested_command=asdict(forward),
        controller_visible_evidence=asdict(o),guard_decision=asdict(issued),application_decision=asdict(duplicate),
        validation_only=dict(static_empty_fixture=True,already_applied_once=True),false_safe=False,false_block=False))
    guard=DevelopmentRecoveryGuard()
    guard.decide(o,forward,now_s=.01)
    older_grid=replace(empty,sequence=2,captured_at_s=-.01)
    older=packet(provider,older_grid,forward,now=0.)
    result=guard.decide(older,forward,now_s=0.)
    assert result.command==Command()
    checks["backward_clock_and_capture_fail_closed"] = True
    rows.append(dict(case="backward_clock",requested_command=asdict(forward),controller_visible_evidence=asdict(older),
        guard_decision=asdict(result),validation_only=dict(clock_reversed=True,geometry_clear=True),false_safe=False,false_block=True))

    vertices=((.24,.06),(.24,-.06),(-.24,-.06),(-.24,.06))
    contact_cases=[
        ("front_contact_reverse",(1.,0.),.25,reverse,False,"AWAY"),
        ("front_contact_forward",(1.,0.),.25,forward,False,"INTO"),
        ("rear_contact_forward",(-1.,0.),.25,forward,False,"AWAY"),
        ("rear_contact_reverse",(-1.,0.),.25,reverse,False,"INTO"),
        ("side_contact_tangent",(0.,1.),.25,forward,False,"TANGENTIAL"),
        ("side_contact_into",(0.,1.),.06,left,True,"INTO"),
        ("rotation_away",(2**-.5,2**-.5),.30*2**-.5,right,True,"AWAY"),
        ("rotation_into",(2**-.5,2**-.5),.30*2**-.5,left,True,"INTO"),
        ("unknown_contact_geometry",(1.,0.),.25,reverse,False,"UNKNOWN"),
    ]
    for name,(nx,ny),offset,requested,rectangular,expected in contact_cases:
        center=(nx*offset,ny*offset)
        segment=LineString([(center[0]+ny*.6,center[1]-nx*.6),
                            (center[0]-ny*.6,center[1]+nx*.6)])
        contact=PrototypeLocalPlanarContactSensorV1().read_fixture([segment],[],1,
            vertices=vertices if rectangular else (),captured_at_s=0.,static_valid_until_s=2.)
        if name=="unknown_contact_geometry":
            contact=replace(contact,attribution_valid=False)
        profile="RECT_R025_V1" if rectangular else "CIRCULAR_FOOTPRINT_V1"
        p=LocalGridClearanceProvider(vertices=vertices if rectangular else (),footprint_id=profile)
        o=packet(p,empty,requested,contact=contact)
        assessment=next(a for a in o.clearance_assessments if a.command==requested)
        assert assessment.contact_departure==expected,(name,assessment.contact_departure)
        guard=DevelopmentRecoveryGuard(footprint_id=profile)
        result=guard.decide(o,requested,now_s=0.)
        result=guard.authorize_application(result,o,0.)
        # Independent pose support sampling, using fixture truth, not measured plane result.
        def outcome(command):
            maximum=-math.inf
            continuous_bound=-math.inf
            final=0.
            for i in range(501):
                t=.1*i/500
                v,w=command.linear_mps,command.angular_radps
                x=v*t if w==0 else v*math.sin(w*t)/w
                y=0. if w==0 else v*(1-math.cos(w*t))/w
                if rectangular:
                    support=max(nx*(x+qx*math.cos(w*t)-qy*math.sin(w*t))+
                                ny*(y+qx*math.sin(w*t)+qy*math.cos(w*t)) for qx,qy in vertices)
                else:
                    support=nx*x+ny*y+.25
                maximum=max(maximum,support-offset)
                final=offset-support
                if i < 500:
                    step=.1/500
                    mid=t+step/2
                    theta=w*mid
                    points=vertices if rectangular else ((0.,0.),)
                    acceleration_bound=abs(v*w)+(.25*w*w if rectangular else 0.)
                    for qx,qy in points:
                        start=(nx*(x+qx*math.cos(w*t)-qy*math.sin(w*t))+
                               ny*(y+qx*math.sin(w*t)+qy*math.cos(w*t)))
                        if not rectangular:start+=.25
                        velocity=(nx*(v*math.cos(theta)+w*(-qx*math.sin(theta)-qy*math.cos(theta)))+
                                  ny*(v*math.sin(theta)+w*(qx*math.cos(theta)-qy*math.sin(theta))))
                        upper=start+max(0.,velocity+acceleration_bound*step/2)*step-offset
                        continuous_bound=max(continuous_bound,upper)
            return dict(max_penetration_m=max(0.,maximum),endpoint_gap_m=final,
                        continuous_penetration_bound_m=max(0.,continuous_bound),
                        strictly_separates=continuous_bound<=1e-9 and final>1e-9)
        requested_truth=outcome(requested)
        actual_truth=outcome(result.command)
        requested_safe=assessment.verdict==ClearanceVerdict.SAFE
        false_safe=(requested_safe and not requested_truth["strictly_separates"]) or (
            result.command!=Command() and not actual_truth["strictly_separates"])
        assert not false_safe,name
        if name in {"side_contact_tangent","side_contact_into","unknown_contact_geometry"}:
            assert result.command==Command(),name
        rows.append(dict(case=name,requested_command=asdict(requested),
            raw_local_contact_evidence=asdict(contact),controller_visible_evidence=asdict(o),guard_decision=asdict(result),
            provider_requested_assessment=asdict(assessment),validation_only=dict(requested=requested_truth,applied=actual_truth),
            false_safe=false_safe,false_block=requested_truth["strictly_separates"] and result.command==Command()))
    checks["contact_matrix_locally_certified_departure_only"] = True

    # Isolated signed maneuver phases; all progress evidence is body-local, never truth.
    signed_cases=[("reverse_actual_reverse",BodyMotion(-.022,0,0),"BACK_OFF"),
                  ("reverse_actual_forward",BodyMotion(.022,0,0),"FAILED"),
                  ("reverse_lateral_slip",BodyMotion(0,.022,0),"FAILED"),
                  ("insufficient_reverse_distance",BodyMotion(-.05,0,0),"BACK_OFF"),
                  ("correct_reverse_distance",BodyMotion(-.10,0,0),"TURN")]
    for name,body,expected in signed_cases:
        simulator=ScriptedRigidBodySimulator()
        simulator.execute_script(body.forward_m,body.lateral_m,body.yaw_rad)
        measured=simulator.local_sensor()
        core=DevelopmentRecovery()
        initial=replace(o,sequence=1,dt_s=.1,contact=True,body=BodyMotion(0,0,0))
        core.decide(initial,forward)
        used=replace(initial,sequence=2,contact=False,body=measured)
        result=core.decide(used,forward)
        assert result.state==expected,(name,result.state)
        if body.forward_m>=0 or body.lateral_m!=0:
            assert core.travel_m==0
        rows.append(dict(case=name,requested_command=asdict(reverse),controller_visible_evidence=asdict(used),
            controller_recovery_decision=asdict(result),test_layer="SIGNED_CORE_PHASE",signed_estimate=dict(forward_m=core.back_off_forward_m,
                lateral_m=core.back_off_lateral_m,yaw_rad=core.back_off_yaw_rad,intended_direction=core.back_off_direction,
                attributed_progress_m=core.travel_m),validation_only=simulator.validate(),false_safe=False,false_block=False))
    for sign in (1.,-1.):
        for correct in (True,False):
            core=DevelopmentRecovery()
            core.state="TURN";core.turn_direction=sign;core.travel_m=.10
            core.previous_command=Command(0,sign*.9)
            yaw=sign*.9 if correct else -sign*.9
            simulator=ScriptedRigidBodySimulator();simulator.execute_script(0.,0.,yaw)
            used=replace(o,sequence=1,dt_s=1.,contact=False,body=simulator.local_sensor())
            result=core.decide(used,forward)
            assert result.state==("VERIFY" if correct else "FAILED")
            rows.append(dict(case=("correct" if correct else "incorrect")+"_turn_sign_"+str(sign),
                requested_command=asdict(Command(0,sign*.9)),controller_visible_evidence=asdict(used),
                controller_recovery_decision=asdict(result),test_layer="SIGNED_CORE_PHASE",signed_estimate=dict(yaw_rad=core.turn_signed_yaw_rad,
                intended_direction=sign,attributed_turn_rad=core.rotation_rad),
                validation_only=simulator.validate(),false_safe=False,false_block=False))
    checks["signed_maneuver_matrix"] = True
    # Post-stop motion is visible, but cannot count as execution of a stopped command.
    core=DevelopmentRecovery();core.state="BACK_OFF";core.previous_command=Command()
    simulator=ScriptedRigidBodySimulator();simulator.execute_script(-.10,0.,0.)
    uncommanded=replace(o,sequence=1,contact=False,body=simulator.local_sensor())
    result=core.decide(uncommanded,forward)
    assert core.travel_m==0 and core.state=="FAILED"
    checks["uncommanded_motion_cannot_complete_maneuver"] = True
    rows.append(dict(case="uncommanded_recovery_motion",requested_command=asdict(Command()),
        controller_visible_evidence=asdict(uncommanded),controller_recovery_decision=asdict(result),
        test_layer="SIGNED_CORE_PHASE",validation_only=simulator.validate(),false_safe=False,false_block=False))
    # Unknown timing/geometry cannot be turned into hardware or dynamic claims.
    unknown=packet(provider,replace(empty,static_scene_declared=False),forward)
    assert unknown.clearance_assessments[0].verdict==ClearanceVerdict.SAFE
    assert unknown.clearance_assessments[0].temporal is None
    assert DevelopmentRecoveryGuard().decide(unknown,forward,now_s=0.).command==Command()
    checks["spatial_safe_is_distinct_from_temporal_authorization"] = True
    # Backend provenance does not select branches in Common Recovery.
    o=packet(provider,empty,forward)
    substitution=replace(o,clearance_assessments=tuple(
        replace(a,temporal=replace(a.temporal,source_model="TEST_REPLACEMENT_BACKEND")) for a in o.clearance_assessments))
    assert DevelopmentRecoveryGuard().decide(o,forward,now_s=0.).command==DevelopmentRecoveryGuard().decide(substitution,forward,now_s=0.).command
    checks["provider_provenance_substitution_without_guard_redesign"] = True
    result=DevelopmentRecoveryGuard().decide(substitution,forward,now_s=0.)
    rows.append(dict(case="provider_substitution",requested_command=asdict(forward),
        controller_visible_evidence=asdict(substitution),guard_decision=asdict(result),
        validation_only=dict(static_empty_fixture=True),false_safe=False,false_block=False))
    # A contact surface does not excuse another obstacle.
    from shapely.geometry import box
    wall=LineString([(.25,-.6),(.25,.6)])
    contact=PrototypeLocalPlanarContactSensorV1().read_fixture([wall],[box(-.28,-.01,-.26,.01)],1,
        captured_at_s=0.,static_valid_until_s=2.)
    blocked=packet(provider,empty,reverse,contact=contact)
    result=DevelopmentRecoveryGuard().decide(blocked,reverse,now_s=0.)
    assert result.command==Command()
    checks["contact_departure_residual_obstacle_stops"] = True
    from validate_local_clearance_provider import independent_validation
    validation=independent_validation([box(-.28,-.01,-.26,.01)],reverse,.1)
    assert validation["physical_sweep_intersects"]
    rows.append(dict(case="contact_plus_secondary_obstacle",requested_command=asdict(reverse),
        controller_visible_evidence=asdict(blocked),guard_decision=asdict(result),
        validation_only=validation,false_safe=False,false_block=False))
    # A declared LOCAL speed bound, not simulator future positions, protects the
    # whole observation-to-expiry interval. No traffic or object identity involved.
    from shapely.geometry import Point
    for name,geometries in (("bounded_motion_clear",[]),
                             ("bounded_obstacle_moves_after_capture",[Point(.35,0.).buffer(.002)]),
                             ("bounded_motion_unknown_ingress",[])):
        grid=area.synthesize_local(geometries,1,captured_at_s=0.)
        grid=replace(grid,max_obstacle_speed_mps=1.,motion_model_valid_until_s=.15)
        if name=="bounded_motion_unknown_ingress":
            from sensor_recovery_types import CellObservation
            grid=replace(grid,width=1,height=1,cells=(CellObservation.FREE,))
        t=TemporalAuthorization(0.,0.,0.,.1,.15,0.,source_model="LOCAL_BOUNDED_MOTION_V1",max_obstacle_speed_mps=1.)
        assessments=tuple(provider.assess(grid,c,.1,temporal=t) for c in commands)
        observation=LocalObservation(1,.1,BodyMotion(0,0,0),False,True,(2.,)*8,False,assessments,0.)
        guard=DevelopmentRecoveryGuard()
        result=guard.decide(observation,forward,now_s=0.)
        applied=guard.authorize_application(result,observation,0.)
        expected=name=="bounded_motion_clear"
        assert (applied.command==forward)==expected
        # Independent prescribed obstacle trajectory, evaluated after the decision.
        collision=False
        if geometries:
            for i in range(501):
                time=.1*i/500
                obstacle_x=.35-.9*time
                body_x=.22*time
                collision=collision or obstacle_x-body_x <= .25+.002+.020
        assert not (applied.command!=Command() and collision)
        rows.append(dict(case=name,requested_command=asdict(forward),controller_visible_evidence=asdict(observation),
            guard_decision=asdict(result),application_decision=asdict(applied),
            validation_only=dict(requested_sweep_intersects_moving_obstacle=collision,
                                 obstacle_motion_script="0.35m -> 0.26m at 0.9m/s" if geometries else "empty",
                                 declared_speed_bound_mps=1.),false_safe=False,
            false_block=name=="bounded_motion_unknown_ingress"))
    checks["bounded_local_motion_reachability_without_future_truth"] = True
    # End-to-end opted-in IRSim evidence: truthful raw ranges/body increments,
    # local area/plane synthesis, guard, application check, physics, then validator.
    import tempfile
    import irsim
    from sensor_recovery_sim import PrototypeLocalSensorsV1, DevelopmentPhysics, GroundTruthValidator
    physical=[]
    with tempfile.TemporaryDirectory(prefix="swarm_temporal_contact_v1_") as directory:
        for name,wall_x in (("frontal_contact_episode",1.34),("rear_contact_episode",.66)):
            world=Path(directory)/(name+".yaml")
            world.write_text("world: {height: 4, width: 4, step_time: 0.1, sample_time: 0.1, collision_mode: stop}\n"
                "robot:\n  kinematics: {name: diff}\n  shape: {name: circle, radius: 0.25}\n"
                "  state: [1.0, 1.0, 0.0]\n  vel_max: [0.8, 1.0]\n"
                f"obstacle:\n  - {{shape: {{name: rectangle, length: 0.18, width: 2.0}}, state: [{wall_x}, 1.0, 0.0]}}\n",
                encoding="utf-8")
            env=irsim.make(str(world),display=False,disable_all_plot=True)
            sensing=PrototypeLocalSensorsV1(env);physics=DevelopmentPhysics(env);validator=GroundTruthValidator(env)
            guard=DevelopmentRecoveryGuard();trace=[]
            observation=sensing.read()
            try:
                for tick in range(70):
                    now=tick*.1
                    grid=area.read(env,0,observation.sequence,static_scene_declared=True,
                                   captured_at_s=now,static_valid_until_s=now+1.)
                    contact=PrototypeLocalPlanarContactSensorV1().read(env,0,observation.sequence,
                                   captured_at_s=now,static_valid_until_s=now+1.)
                    timing=TemporalAuthorization(now,now,0.,.1,now+1.,0.)
                    assessments=tuple(provider.assess(grid,c,.1,temporal=timing,
                                    contact=contact if contact.planes else None) for c in commands)
                    observation=replace(observation,captured_at_s=now,clearance_assessments=assessments)
                    decision=guard.decide(observation,forward,now_s=now)
                    applied=guard.authorize_application(decision,observation,now)
                    encoder=physics.step(applied.command)
                    next_observation=sensing.read()
                    truth=validator.read()  # independent, after all decisions/application
                    trace.append(dict(requested_command=asdict(forward),controller_visible_evidence=asdict(observation),
                        provider_results=[asdict(a) for a in assessments],guard_decision=asdict(decision),
                        application_decision=asdict(applied),encoder_estimate=asdict(encoder),validation_only=truth,
                        signed_estimate=dict(forward_m=guard._core.back_off_forward_m,
                            lateral_m=guard._core.back_off_lateral_m,yaw_rad=guard._core.turn_signed_yaw_rad,
                            intended_direction=guard._core.back_off_direction)))
                    observation=next_observation
                    if applied.status in {RecoveryStatus.COMPLETED,RecoveryStatus.FAILED}:break
                assert applied.status==RecoveryStatus.COMPLETED,(name,applied.reason)
                signed_truth=sum(t["validation_only"]["dx_world_m"] for t in trace)
                assert (-1 if wall_x>1 else 1)*signed_truth >= .10
                physical.append(dict(case=name,pass_all=True,signed_truth_world_x_m=signed_truth,rows=trace))
            finally:env.end()
    checks["guarded_irsim_front_and_rear_episodes_complete_with_signed_truth"] = True
    return dict(classification="NOT_RESEARCH_DATA; CATEGORY_C_STATIC_PLANAR_CONTACT",
                false_safe=sum(r["false_safe"] for r in rows),false_block=sum(r["false_block"] for r in rows),
                checks=checks,cases=rows,physical_episodes=physical)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--enable-prototype",action="store_true")
    p.add_argument("--output",type=Path,default=ROOT/"results/recovery_temporal_contact_v1/run.json")
    a=p.parse_args()
    if not a.enable_prototype:p.error("Explicit --enable-prototype required")
    result=run();a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(len(result['cases']),"cases PASS; false-safe",result['false_safe'],"false-block",result['false_block'],
          "SHA256",hashlib.sha256(a.output.read_bytes()).hexdigest())
