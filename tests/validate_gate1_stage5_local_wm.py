"""Deterministic signed-motion, provenance, inhibition and uncertainty witnesses."""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from c2_working_memory import CycleWorkingMemory, WMEntry
from sensor_recovery_types import BodyMotion
from wm_motion_boundary import MotionInterval, MotionSample, WorkingMemoryMotionBoundary
from wm_motion_sim import WorkingMemoryMotionComposer
from sensor_recovery_types import Command, LocalObservation
from validate_task_transactions import configured


def fresh():
    memory = CycleWorkingMemory(enabled=True, local_motion=True)
    assert memory.start_cycle(1, home_qualified=True)
    return memory, WorkingMemoryMotionBoundary()


def interval(i=1, owner='TASK', cycle=1):
    return MotionInterval(0, cycle, i, i, i, float(i - 1), float(i), owner)


def apply(memory, boundary, body, i=1, *, expected=None, packet=None, record=True):
    expected = interval(i) if expected is None else expected
    packet = MotionSample(expected, body) if packet is None else packet
    return boundary.consume(memory, expected, packet, record_breadcrumb=record)


def run():
    checks, rows = {}, []
    def check(name, value):
        assert value, name
        checks[name] = True
    vectors = [('forward', BodyMotion(.1, 0., 0.), (.1, 0., 0.)),
               ('reverse', BodyMotion(-.1, 0., 0.), (-.1, 0., 0.)),
               ('lateral', BodyMotion(0., -.1, 0.), (0., -.1, 0.)),
               ('yaw', BodyMotion(0., 0., .2), (0., 0., .2)),
               ('zero', BodyMotion(0., 0., 0.), (0., 0., 0.))]
    for name, body, expected_pose in vectors:
        m, b = fresh(); apply(m, b, body)
        check(name, m.is_valid and all(math.isclose(x, y, abs_tol=1e-12) for x, y in
                                     zip((m.x_m, m.y_m, m.heading_rad), expected_pose)))
        rows.append(dict(case=name, sample=asdict(body), estimate=[m.x_m, m.y_m, m.heading_rad]))
    m, b = fresh(); m.heading_rad = math.pi / 2
    apply(m, b, BodyMotion(.1, .05, .2))
    check('mixed_translation_preceding_frame', math.isclose(m.x_m, -.05, abs_tol=1e-12) and
          math.isclose(m.y_m, .1, abs_tol=1e-12) and math.isclose(m.heading_rad, math.pi / 2 + .2))
    m, b = fresh()
    for i in range(1, 6): apply(m, b, BodyMotion(.05, 0., 0.), i)
    check('short_movements_spacing_threshold', m.size == 2 and math.isclose(m.entries[-1].x_m, .25))
    apply(m, b, BodyMotion(-.3, 0., 0.), 6)
    check('reverse_breadcrumb', m.size == 3 and m.entries[-1].x_m < 0.)
    m, b = fresh(); apply(m, b, BodyMotion(0., 0., .9))
    check('pure_yaw_no_breadcrumb', m.size == 1)
    m, b = fresh(); apply(m, b, BodyMotion(.5, 0., 0.), record=False)
    check('return_translation_no_outbound_crumb', m.size == 1 and m.x_m == .5)
    m = CycleWorkingMemory(enabled=True, local_motion=True, maximum_entries=3)
    m.start_cycle(1, home_qualified=True); b = WorkingMemoryMotionBoundary()
    for i in range(1, 7): apply(m, b, BodyMotion(.3, 0., 0.), i)
    check('bounded_pruning_origin_preserved', m.size == 3 and m.entries[0].x_m == 0. and m.prune_count == 4)
    for label, mutate in [('stale_sequence', lambda x: replace(x, sequence=0)),
                          ('wrong_scout', lambda x: replace(x, scout_id=1)),
                          ('wrong_cycle', lambda x: replace(x, cycle_id=2)),
                          ('wrong_generation', lambda x: replace(x, generation=2)),
                          ('next_interval', lambda x: replace(x, interval_id=2)),
                          ('wrong_owner', lambda x: replace(x, owner='RECOVERY')),
                          ('wrong_start', lambda x: replace(x, start_s=-1.)),
                          ('wrong_end', lambda x: replace(x, end_s=2.))]:
        m, b = fresh(); e = interval(); sample = MotionSample(mutate(e), BodyMotion(.1, 0., 0.))
        apply(m, b, sample.body, expected=e, packet=sample)
        check(label, not m.is_valid and m.x_m == 0.)
    for name, body in [('invalid', BodyMotion(.1, 0., 0., False)),
                       ('nonfinite', BodyMotion(float('nan'), 0., 0.)),
                       ('malformed', BodyMotion(None, 0., 0.)),
                       ('outside_sensor_model', BodyMotion(2., 0., 0.))]:
        m, b = fresh(); apply(m, b, body)
        check(name + '_required_uncertain', not m.is_valid and m.x_m == 0.)
    m, b = fresh(); b.consume(m, interval(), None, record_breadcrumb=True)
    check('missing_required_uncertain', not m.is_valid)
    class CapabilityBody(BodyMotion):
        pass
    cap = CapabilityBody(0., 0., 0.)
    object.__setattr__(cap, 'environment', object())
    isolated, boundary = fresh(); apply(isolated, boundary, cap)
    check('capability_body_subclass_rejected', not isolated.is_valid)
    apply(m, b, BodyMotion(.1, 0., 0.), 2)
    check('later_valid_cannot_heal', not m.is_valid and m.x_m == 0.)
    apply(m, b, BodyMotion(0., 0., 0.), 3)
    check('zero_cannot_heal', not m.is_valid)
    check('home_alone_no_cycle_cannot_heal', not m.start_cycle(1) and not m.is_valid)
    check('home_qualified_same_cycle_cannot_heal', not m.start_cycle(1, home_qualified=True) and not m.is_valid)
    m.reset(); check('ordinary_reset_cannot_heal', not m.is_valid)
    m.start_cycle(2, home_qualified=True)
    check('qualified_new_cycle_discards_route', m.is_valid and m.cycle_id == 2 and
          m.size == 1 and (m.x_m, m.y_m, m.heading_rad) == (0., 0., 0.))
    m, b = fresh(); body = BodyMotion(.1, 0., 0.); e = interval(); sample = MotionSample(e, body)
    apply(m, b, body); b.consume(m, e, sample, record_breadcrumb=True)
    check('replay_no_double_update', m.is_valid and m.x_m == .1)
    b.consume(m, interval(2), sample, record_breadcrumb=True)
    check('old_sample_not_new_interval', not m.is_valid and m.x_m == .1)
    for owner in ('RECOVERY', 'RESET_HANDOFF', 'QUARANTINED', 'REFUSED', 'VERIFY', 'TERMINAL'):
        m, b = fresh(); e = interval(owner=owner)
        b.consume(m, e, None, record_breadcrumb=True)
        check(owner + '_no_update_no_uncertainty', m.is_valid and m.x_m == 0.)
        m.mark_uncertain('previous_loss'); b.consume(m, interval(2, owner), None, record_breadcrumb=True)
        check(owner + '_cannot_heal', not m.is_valid)
    m, b = fresh()
    for i, owner in [(1, 'TASK'), (2, 'RECOVERY'), (3, 'TASK')]:
        e = interval(i, owner); b.consume(m, e, MotionSample(e, BodyMotion(.1, 0., 0.)), record_breadcrumb=True)
    check('physical_sequence_guard_gap_allowed', m.is_valid and math.isclose(m.x_m, .2))
    # The previous two indistinguishable physical histories remain distinct only
    # in this independent witness. Neither outcome is provided to the boundary.
    for hidden_progress in (.022, -.022):
        m, b = fresh(); m.x_m = .025; m.entries.append(WMEntry(1, .3, 0.))
        apply(m, b, BodyMotion(0., 0., 0., False)); apply(m, b, BodyMotion(0., 0., 0.), 2)
        check('lost_history_no_false_pop_' + str(hidden_progress), not m.pop_if_reached(1) and m.size == 2)
        rows.append(dict(case='indistinguishable_history', validation_only_target_distance=.3-(.025+hidden_progress),
                         controller_estimate=m.x_m, validity=m.validity, pop=m.pop_count))
    m.mark_uncertain('lost')
    check('uncertain_no_read_pop_skip_snapshot', m.return_target(1) is None and
          not m.pop_if_reached(1) and not m.skip_unreachable(1) and m.snapshot_route() is None)
    r, scout, observation, transactions = configured('return_wm_pop')
    memory, boundary = fresh(); scout.working_memory = memory
    apply(memory, boundary, BodyMotion(.4, 0., .2))
    r._synthesize_task_observation = lambda _: observation
    def forbid_pose(*args, **kwargs): raise AssertionError('Return used pose truth')
    r._pose = forbid_pose
    check('valid_return_pop_local', r._command_for(scout, None)[2] == 'WM_POP_RETRACE')
    check('valid_return_heading_local', r._command_for(scout, None)[2] == 'WM_RETRACE_TURN_45')
    # Clock/sequence closure tests use fake local sensor values; no pose source.
    m, b = fresh(); scout = SimpleNamespace(scout_id=0, working_memory=m, phase='EXPLORE')
    clock = SimpleNamespace(time=0., step_time=.1)
    proposal = SimpleNamespace(generation=1, command=(.1, 0.))
    applied = SimpleNamespace(task_progress_allowed=True, command=Command(.1, 0.))
    runtime = SimpleNamespace(_receipts={0: (proposal, None, None, applied, True)})
    c = WorkingMemoryMotionComposer.__new__(WorkingMemoryMotionComposer)
    c._runner = SimpleNamespace(env=clock, scouts=[scout], _recovery_runtime=lambda: runtime)
    c._interval_id=0; c._pending={}; c._samples={}; c._base_time={0:0.}; c._baseline_good={}
    sensor = SimpleNamespace(sequence=0, read=lambda: None); c._sensors={0:sensor}
    c.bind_batch(); clock.time=.1; c.close_batch()
    check('composer_missing_packet_is_unavailable', c._samples[0] is None)
    check('composer_missing_packet_uncertain', b.consume(m,c._pending[0][0],c._samples[0],record_breadcrumb=True)=='WM_UNCERTAIN')
    def read():
        sensor.sequence += 1
        return LocalObservation(sensor.sequence,.1,BodyMotion(.01,0.,0.),False,True,(2.,)*8)
    sensor.read=read; c.bind_batch(); clock.time=.2; c.close_batch()
    check('composer_gap_not_falsely_certified', not c._samples[0].body.valid)
    c.bind_batch(); clock.time=.3; c.close_batch()
    check('composer_source_baseline_recovers_without_healing_wm', c._samples[0].body.valid and not m.is_valid)
    c.bind_batch(); clock.time=.5; c.close_batch()
    check('composer_wrong_clock_rejected', c._samples[0].interval != c._pending[0][0])
    def read_capability():
        sensor.sequence += 1
        return LocalObservation(sensor.sequence,.1,cap,False,True,(2.,)*8)
    sensor.read=read_capability; c.bind_batch(); clock.time=.6; c.close_batch()
    check('composer_drops_capability_before_controller_boundary', type(c._samples[0].body) is BodyMotion and
          not c._samples[0].body.valid and not hasattr(c._samples[0].body,'environment'))
    # Real existing navigation/task journals under environment/pose poison.
    for kind in ('return_wm_pop', 'return_wm_skip', 'em_shortcut'):
        r, scout, observation, transactions = configured(kind)
        scout.working_memory.local_motion = True
        scout.working_memory.mark_uncertain('poison')
        def forbidden(*args, **kwargs): raise AssertionError('GT or invalid WM consumer used')
        r._pose = forbidden
        for name in ('pop_if_reached', 'return_target', 'skip_unreachable'):
            setattr(scout.working_memory, name, forbidden)
        # Test direct controller path; journal methods must never touch poisoned WM.
        r._synthesize_task_observation = lambda _: observation
        before = (scout.working_memory.read_count, scout.working_memory.pop_count,
                  scout.working_memory.skip_count, list(scout.working_memory.entries))
        result = r._command_for(scout, None)
        check(kind + '_inhibited_under_gt_poison', not result[2].startswith(('WM_', 'EM_')) and
              before == (scout.working_memory.read_count, scout.working_memory.pop_count,
                         scout.working_memory.skip_count, list(scout.working_memory.entries)))
    return dict(checks=checks, pass_count=len(checks), fail_count=0, rows=rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--output', type=Path, required=True); a = p.parse_args()
    result = run(); a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2, sort_keys=True), encoding='utf8')
    print(result['pass_count'], 'Stage 5 local WM checks PASS')
