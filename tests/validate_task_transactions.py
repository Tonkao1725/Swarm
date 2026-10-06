"""Deterministic Stage 3 veto and stale/atomicity falsification."""
from dataclasses import replace, asdict, FrozenInstanceError
from pathlib import Path
from types import SimpleNamespace
import json
import math
import random
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from task_transaction import TaskTransactions, TaskAuthorizationRequest
from validate_environment_accounting import fixture
from validate_gate1_stage0_stage1 import plain
from c2_working_memory import CycleWorkingMemory, WMEntry
from c3_experience_memory import ScoutExperienceMemory


def configured(kind):
    r, s, sensor = fixture(payload=.98 if kind == 'harvest_complete' else 0.)
    r.safe_front_m = .72
    r.turn_side_clearance_m = .42
    r.linear_speed_mps = .22
    r.angular_speed_radps = .90
    r.turn_angle_rad = math.pi / 4
    r.escape_turn_limit = 8
    r.return_stationary_turn_limit = 144
    r.return_obstacle_escape_min_translation_m = .25
    r.bypass_departure_step_count = 33
    r.working_memory_enabled = r.experience_memory_enabled = False
    r.env.robot_list = [SimpleNamespace(stop_flag=True, collision_flag=True)]
    packet = r._synthesize_task_observation(sensor)
    # Default local Home evidence is true in the accounting fixture.
    if kind.startswith('explore') or kind.startswith('return') or kind.startswith('em'):
        s.phase = 'RETURN_HOME' if kind.startswith('return') else 'EXPLORE'
        packet = replace(packet, light=replace(packet.light, detected=False),
                         home=replace(packet.home, nest_presence=False))
        if not kind.startswith('return'):
            s.harvest_resource_id = None
    if kind == 'explore_acquire':
        packet = replace(packet, light=replace(packet.light, detected=True))
    if kind == 'explore_random':
        seed = next(i for i in range(10000) if random.Random(i).random() < .012)
        s.rng = random.Random(seed)
    if kind == 'explore_escape':
        packet = replace(packet, ranges=replace(packet.ranges, front_m=.1))
    if kind == 'explore_recovery':
        s.recovery_stage = 'BACK_OFF'
        s.recovery_steps_remaining = 2
    if kind == 'harvest_loss':
        packet = replace(packet, light=replace(packet.light, detected=False))
        r._environment_accounting()._acquisition[0] = (5., SimpleNamespace(detected=False, endpoint_id='SOURCE'))
    if kind == 'harvest_retarget':
        s.harvest_resource_id = 'OTHER'
    if kind == 'return_home':
        packet = replace(packet, home=replace(packet.home, nest_presence=True))
    if kind.startswith('return_wm') or kind.startswith('em'):
        r.working_memory_enabled = True
        s.working_memory = CycleWorkingMemory(enabled=True)
        s.working_memory.start_cycle(s.cycle_id)
        s.working_memory.entries.append(WMEntry(s.cycle_id, 0. if kind == 'return_wm_pop' else 1., 0.))
    if kind == 'return_wm_skip':
        s.wm_target_lock = (1., 0.)
        s.wm_stuck_ticks = r.return_stationary_turn_limit - 1
    if kind.startswith('em'):
        r.experience_memory_enabled = True
        s.experience_memory = ScoutExperienceMemory(enabled=True, scout_id=0)
        s.experience_memory.active_experience_id = 'E1'
        s.experience_memory.active_route = [(0., 0.), (0., 0.) if kind == 'em_reach' else (1., 0.), (2., 0.)]
    if kind.startswith('deliver'):
        s.phase = 'DELIVER'
        s.carried_harvest_energy = 1.
        s.collected_at_s = 4.
        if kind == 'deliver_trip_complete':
            r.mission_mode = 'trip_limited'
            s.trip_id = r.trip_count
    return r, s, packet, TaskTransactions(r)


def run():
    checks, rows = {}, []
    kinds = ['explore_forward', 'explore_random', 'explore_escape', 'explore_acquire',
             'explore_recovery', 'harvest_active', 'harvest_complete', 'harvest_loss',
             'harvest_retarget', 'return_ordinary', 'return_home', 'return_wm_pop',
             'return_wm_skip', 'em_reach', 'em_shortcut', 'deliver_cycle', 'deliver_trip_complete']
    for kind in kinds:
        r, s, observation, owner = configured(kind)
        before = plain(s)
        nest = (r.nest_energy, r.gross_delivered_energy, r.total_nest_withdrawal)
        latch = vars(r.env.robot_list[0]).copy()
        proposals = []
        for _ in range(3):
            proposal = owner.propose(s, observation)
            assert plain(s) == before, (kind, 'proposal mutation')
            proposals.append(asdict(proposal))
            result = owner.resolve(proposal, s, observation.sequence, allow=False)
            assert result[:3] == (0., 0., 'TASK_VETO')
            assert plain(s) == before, (kind, 'veto mutation')
            assert vars(r.env.robot_list[0]) == latch
            assert (r.nest_energy, r.gross_delivered_energy, r.total_nest_withdrawal) == nest
        # Compare acceptance after repeated vetoes with fresh historical task.
        expected_r, expected_s, expected_obs, _ = configured(kind)
        expected_r._synthesize_task_observation = lambda _: expected_obs
        expected = expected_r._command_for(expected_s, None)
        accepted = owner.propose(s, observation)
        result = owner.resolve(accepted, s, observation.sequence)
        assert result[:3] == expected[:3], kind
        assert plain(s) == plain(expected_s), kind
        checks['veto_retry_accept_' + kind] = True
        rows.append(dict(case=kind, before=before, proposals=proposals, accepted=asdict(accepted), after=plain(s)))
        accepted_state = plain(s)
        try:
            owner.resolve(accepted, s, observation.sequence)
        except ValueError:
            assert plain(s) == accepted_state
        else:
            raise AssertionError('Double commit')
    checks['double_commit_rejected_all_cases'] = True
    for mode in ['after_veto', 'wrong_scout', 'sequence', 'version', 'intervening', 'malformed', 'capability', 'before_commit_exception', 'invalid_authorization']:
        r, s, observation, owner = configured('explore_random')
        p = owner.propose(s, observation)
        seq, target, candidate = observation.sequence, s, p
        if mode == 'after_veto':
            owner.resolve(p, s, seq, allow=False)
        if mode == 'wrong_scout':
            target = configured('explore_random')[1]
        if mode == 'sequence':
            seq += 1
        if mode == 'version':
            owner._generation[0] = 1
        if mode == 'intervening':
            s.resource_found_count += 1
        if mode == 'malformed':
            candidate = SimpleNamespace(token=p.token)
        if mode == 'capability':
            candidate = replace(p, events=(r.env,))
        if mode == 'before_commit_exception':
            def fail(_):
                raise RuntimeError('injected before commit')
            r._development_before_task_commit = fail
        before = plain(s)
        try:
            owner.resolve(candidate, target, seq, allow=1 if mode == 'invalid_authorization' else True)
        except (ValueError, RuntimeError):
            assert plain(s) == before, mode
        else:
            raise AssertionError(mode)
        checks['reject_' + mode] = True
    # Actual wrapper exception in authorization cannot advance state.
    r, s, obs, _ = configured('explore_random')
    r.development_task_transactions = True
    r._synthesize_task_observation = lambda _: obs
    def authorization_failure(_):
        raise RuntimeError('authorization failure')
    r._development_task_authorization = authorization_failure
    before = plain(s)
    try:
        r._command_for(s, None)
    except RuntimeError:
        assert plain(s) == before
        assert not r._task_transactions._prepared
    else:
        raise AssertionError('Expected authorization exception')
    checks['authorization_failure_discards'] = True
    # Mandatory energy/time are separate from denied task accounting.
    r, s, obs, owner = configured('harvest_complete')
    p = owner.propose(s, obs)
    owner.resolve(p, s, obs.sequence, allow=False)
    before_energy, before_payload = s.internal_energy, s.carried_harvest_energy
    r.env.time += .1
    ack = r._environment_accounting().charge(0, .2, -.4)
    assert s.internal_energy == before_energy - .01 * (.2 + .07 * .4)
    assert s.carried_harvest_energy == before_payload and r.nest_energy == 0.
    checks['mandatory_physical_debit_time_with_veto'] = True
    # No controller registry/backend lookup; owner retains captured authority.
    r, s, obs, owner = configured('harvest_active')
    class Poison:
        def __getattribute__(self, name):
            raise AssertionError('Task inspected raw environment capability: ' + name)
    r.energy_sensor = Poison()
    r.env = SimpleNamespace(time=5., step_time=.1)
    p = owner.propose(s, obs)
    owner.resolve(p, s, obs.sequence)
    assert s.carried_harvest_energy == .05
    checks['accounting_controller_poisoned'] = True
    # Generation invalidates a sibling proposal even if its decision was the
    # same; commit is never a decision recomputation.
    r, s, obs, owner = configured('harvest_active')
    first, second = owner.propose(s, obs), owner.propose(s, obs)
    owner.resolve(second, s, obs.sequence)
    before = plain(s)
    try:
        owner.resolve(first, s, obs.sequence)
    except ValueError:
        assert plain(s) == before
    else:
        raise AssertionError('Stale sibling proposal committed')
    checks['stale_sibling_rejected'] = True
    r, s, obs, owner = configured('harvest_active')
    p = owner.propose(s, obs)
    r._environment_accounting()._acquisition[0][1].detected = False
    before = plain(s)
    try:
        owner.resolve(p, s, obs.sequence)
    except ValueError:
        assert plain(s) == before
    else:
        raise AssertionError('Changed accounting eligibility committed')
    checks['intervening_authoritative_eligibility_rejected'] = True
    r, s, obs, owner = configured('explore_forward')
    before = plain(s)
    p = owner.propose(s, None)
    result = owner.resolve(p, s, -1)
    assert result[2] == 'TASK_OBSERVATION_UNAVAILABLE' and plain(s) == before
    checks['missing_observation_holds_without_rng'] = True
    p = owner.propose(s, obs)
    try:
        p.scout_id = 9
    except FrozenInstanceError:
        pass
    else:
        raise AssertionError('Mutable proposal')
    request = TaskAuthorizationRequest(p.token, p.scout_id, p.generation, p.observation_sequence, p.command)
    assert set(asdict(request)) == {'token', 'scout_id', 'generation', 'observation_sequence', 'command'}
    def scalar_tree(value):
        if value is None or type(value) in (str, int, float, bool):
            return True
        if type(value) is dict:
            return all(type(k) is str and scalar_tree(v) for k, v in value.items())
        if type(value) in (list, tuple):
            return all(scalar_tree(v) for v in value)
        return False
    assert scalar_tree(asdict(p)) and scalar_tree(asdict(request))
    checks['frozen_scalar_capability_closure'] = True
    for kind in ['harvest_active', 'harvest_complete', 'deliver_cycle', 'return_wm_pop', 'em_reach']:
        r, s, obs, owner = configured(kind)
        p = owner.propose(s, obs)
        def fail_before_commit(_):
            raise RuntimeError('injected before accounting/task commit')
        r._development_before_task_commit = fail_before_commit
        before = plain(s)
        try:
            owner.resolve(p, s, obs.sequence)
        except RuntimeError:
            assert plain(s) == before and r.nest_energy == 0.
        else:
            raise AssertionError(kind)
        checks['before_commit_atomic_' + kind] = True
    for mode in ['clock', 'new_observation']:
        r, s, obs, owner = configured('explore_forward')
        p = owner.propose(s, obs)
        if mode == 'clock':
            r.env.time += .1
        else:
            owner.propose(s, replace(obs, sequence=obs.sequence + 1))
        before = plain(s)
        try:
            owner.resolve(p, s, obs.sequence)
        except ValueError:
            assert plain(s) == before
        else:
            raise AssertionError(mode)
        checks['stale_' + mode] = True
    r, s, obs, owner = configured('explore_forward')
    p = owner.propose(s, obs)
    def advance_clock(_):
        r.env.time += .1
    r._development_before_task_commit = advance_clock
    before = plain(s)
    try:
        owner.resolve(p, s, obs.sequence)
    except ValueError:
        assert plain(s) == before
    else:
        raise AssertionError('Clock changed in before-commit seam')
    checks['before_commit_clock_revalidated'] = True
    from swarm_baseline import BaselineSwarmRunner
    for stage1, stage2 in [(False, False), (True, False)]:
        try:
            BaselineSwarmRunner(env=None, run_dir=ROOT, energy_sensor=None, seed=7,
                scout_count=2, duration_s=1., trip_count=1, render_enabled=False,
                development_task_observation=stage1, development_environment_accounting=stage2,
                development_task_transactions=True)
        except ValueError as exc:
            assert 'Stage 3' in str(exc)
        else:
            raise AssertionError('Stage 3 accepted without required owner layers')
    checks['stage3_requires_both_stage1_and_stage2'] = True
    r, s, obs, owner = configured('return_wm_pop')
    p = owner.propose(s, obs)
    original_memory = s.working_memory
    replacement = CycleWorkingMemory(enabled=True)
    replacement.__dict__.update(original_memory.__dict__)
    s.working_memory = replacement
    before = plain(s)
    try:
        owner.resolve(p, s, obs.sequence)
    except ValueError:
        assert plain(s) == before and original_memory.pop_count == 0
    else:
        raise AssertionError('Replaced live mechanism owner committed')
    checks['mechanism_identity_replacement_rejected'] = True
    r, s, obs, owner = configured('explore_forward')
    class PosePoison:
        def __getattribute__(self, name):
            raise AssertionError('Task consumed physical validation pose: ' + name)
    s.previous_pose = PosePoison()
    p = owner.propose(s, obs)
    result = owner.resolve(p, s, obs.sequence)
    assert result[2] == 'EXPLORE_FORWARD'
    checks['independent_physical_pose_sink_poisoned'] = True
    return dict(classification='NOT_RESEARCH_DATA; STAGE3_TRANSACTIONS', checks=checks, rows=rows)

if __name__ == '__main__':
    result = run()
    path = ROOT / 'results/gate1_stage3_v1/transactions.json'
    path.write_text(json.dumps(result, indent=2), encoding='utf8')
    print(len(result['checks']), 'checks PASS')
