"""Actual BaselineSwarmRunner Stage 4 episodes and independent truth sinks."""
import argparse
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from validate_gate1_stage0_stage1 import plain
from energy_sensor import EnergyEndpoint, RandomEndpointEnergySensor
from sensor_recovery_types import BodyMotion, RecoveryStatus
from swarm_baseline import BaselineSwarmRunner


PHYSICAL_FIELDS = {'previous_pose', 'distance_m', 'internal_energy', 'minimum_internal_energy',
                   'stationary_rotation_steps', 'max_stationary_rotation_steps', 'persistent_stationary_turn_deadlock'}
def task_state(s): return {k: v for k, v in plain(s).items() if k not in PHYSICAL_FIELDS}


def episode(name, root):
    import simulation_execution as irsim
    folder = root / name;folder.mkdir(parents=True, exist_ok=True)
    rear = name.startswith('rear')
    unknown = name == 'unknown_conservative'
    near_peer = name == 'near_peer_conservative'
    reset_contact = 'reset_contact' in name
    wall_x = .66 if rear else 1.34
    world = folder / 'world.yaml'
    world.write_text(f'''world: {{height: 4, width: 4, step_time: 0.1, sample_time: 0.1, collision_mode: stop}}
robot:
  kinematics: {{name: diff}}
  shape: {{name: circle, radius: 0.25}}
  state: [1, 1, 0]
  vel_max: [0.8, 1.0]
  sensors:
    - {{name: lidar2d, range_min: 0.05, range_max: 5.0, angle_range: 3.141592653589793, number: 181, noise: false}}
obstacle:
  - {{shape: {{name: rectangle, length: 0.18, width: 2}}, state: [{wall_x}, 1, 0]}}
''', encoding='utf-8')
    env = irsim.make(str(world))
    energy = RandomEndpointEnergySensor(endpoints=(EnergyEndpoint('SOURCE', 1., 1., .5),),
        detection_radius_m=.20, random_seed=1, line_of_sight_margin_m=.03,
        visible_marker_radius_m=.12, guidance_threshold=.001, collect_threshold=.90,
        light_range_scale_m=4.5, blocked_light_factor=0., diffuse_guidance_threshold=.003,
        maximum_diffuse_guidance_distance_m=7., angular_exponent=2., ambient_light=0.)
    runner = BaselineSwarmRunner(env=env, run_dir=folder, energy_sensor=energy,
        seed=7, scout_count=3, duration_s=.5 if unknown or near_peer else 2.8, trip_count=3,
        render_enabled=False, mission_mode='research', nest_energy_target=99,
        working_memory_enabled=True, experience_memory_enabled=True,
        development_task_observation=True, development_environment_accounting=True,
        development_task_transactions=True, development_recovery_guard=True,
        development_recovery_static_fixture=not unknown)
    if not near_peer:
        # Isolate the certified planar-contact model: keep the stationary
        # peer's curved polygon outside the .6m local contact window at entry.
        # This remains inside the unchanged canonical Home region. The
        # original near-peer layout is separately retained as a stop fixture.
        env.robot_list[1].set_state([2.25, 1., 0.])
        env.robot_list[2].set_state([2.6, 1.55, 0.])
    runner.scouts[0].phase = 'HARVEST'
    runner.scouts[0].harvest_resource_id = 'SOURCE'
    runner.scouts[0].carried_harvest_energy = .98
    runner.scouts[1].phase = 'COMPLETE'  # explicitly stationary physical fixture peer
    runner.scouts[2].phase = 'COMPLETE'
    runtime = runner._recovery_runtime()
    checks, snapshots, validated, resets = {}, {}, [], set()
    prepare, read, record = runtime.prepare, runtime._raw.read, runtime.record_after_physics
    terminal_counts = {}
    read_counts = {}
    def sense(sid, command):
        observation = read(sid, command)
        read_counts[sid] = read_counts.get(sid, 0) + 1
        if sid == 0 and reset_contact and read_counts[sid] <= 3:
            return replace(observation, body=BodyMotion(0., 0., 0., False))
        return observation
    runtime._raw.read = sense
    def preparing(scout, sensor):
        if scout.scout_id == 0 and 0 in runtime._receipts:
            previous = runtime._receipts[0][3]
            if previous.status in (RecoveryStatus.COMPLETED, RecoveryStatus.FAILED) and previous.episode_id not in resets:
                terminal_counts[previous.episode_id] = terminal_counts.get(previous.episode_id, 0) + 1
                if terminal_counts[previous.episode_id] == 2:
                    runtime.reset(0, previous.episode_id)
                    resets.add(previous.episode_id)
        snapshots[scout.scout_id] = (task_state(scout), scout.internal_energy)
        return prepare(scout, sensor)
    runtime.prepare = preparing
    def after(scout):
        record(scout)  # independent validator is read only after physics/accounting
        row = json.loads((folder / 'development_recovery_trace.jsonl').read_text(encoding='utf-8').splitlines()[-1])
        before, energy_before = snapshots[scout.scout_id]
        if not row['task_committed']:
            assert task_state(scout) == before, (name, row['time_s'], 'task contaminated')
            truth = row['validation_only']
            expected = .01 * (truth['distance_m'] + .07 * abs(truth['yaw_rad']))
            assert math.isclose(energy_before - row['energy'], expected, rel_tol=0., abs_tol=1e-12)
            assert scout.minimum_internal_energy <= scout.internal_energy
        if scout.scout_id == 0:
            row['task_before'] = before;row['task_after'] = task_state(scout)
            row['energy_before'] = energy_before
            validated.append(row)
    runtime.record_after_physics = after
    # Poison both historical recovery helpers in the real loop. No Gate 2 patch.
    contact_helper = BaselineSwarmRunner._contact_recovery_command
    completion_helper = BaselineSwarmRunner._recovery_physically_succeeded
    def forbidden(*args, **kwargs): raise AssertionError('Historical recovery authority used')
    BaselineSwarmRunner._contact_recovery_command = forbidden
    BaselineSwarmRunner._recovery_physically_succeeded = forbidden
    try:
        summary = runner.run()
    finally:
        BaselineSwarmRunner._contact_recovery_command = contact_helper
        BaselineSwarmRunner._recovery_physically_succeeded = completion_helper
        env.end()
    summary.pop('run_id', None)
    guard_rows = [r for r in validated if not r['task_committed']]
    assert guard_rows
    checks['task_rng_wm_em_resource_suspension'] = True
    checks['physical_energy_exact_actual_body_formula'] = True
    checks['historical_recovery_helpers_poisoned'] = True
    if unknown or near_peer:
        assert all(r['application']['command'] == {'linear_mps': 0., 'angular_radps': 0.} for r in validated)
        assert all(r['application']['reason'] == 'CONTACT_DEPARTURE_UNAVAILABLE' for r in validated)
        checks['unsupported_moving_contact_conservative_stop' if unknown else 'insufficient_peer_plane_extent_conservative_stop'] = True
    else:
        assert any(r['application']['status'] == 'COMPLETED' for r in validated), name
        states = {r['guard_state'] for r in validated}
        assert {'BACK_OFF', 'TURN', 'VERIFY', 'COMPLETE'} <= states
        checks['full_frozen_lifecycle'] = True
        selected = [r for r in guard_rows if abs(r['application']['command']['linear_mps']) > 0]
        assert selected and all(r['application']['command']['linear_mps'] == (.22 if rear else -.22) for r in selected)
        assert sum(r['validation_only']['distance_m'] for r in selected) >= .1
        assert sum(abs(r['validation_only']['yaw_rad']) for r in guard_rows) >= math.pi / 4
        assert any(r['energy'] < r['energy_before'] for r in guard_rows)
        checks['signed_departure_physical_progress_and_energy'] = True
        handoffs = [r for r in validated if r['application']['reason'] == 'RESET_HANDOFF']
        assert handoffs and all(not r['task_committed'] and r['application']['command'] == {
            'linear_mps': 0., 'angular_radps': 0.} for r in handoffs)
        checks['terminal_reset_zero_handoff'] = True
        if reset_contact:
            assert any(r['application']['status'] == 'FAILED' for r in validated)
            contact_handoff = next(r for r in handoffs if r['observation']['contact'])
            following = next(r for r in validated if r['time_s'] > contact_handoff['time_s'])
            assert following['application']['command']['linear_mps'] == (.22 if rear else -.22)
            checks['reset_at_contact_no_departure_until_following_frame'] = True
    return dict(case=name, checks=checks, summary=summary, rows=validated,
                world_sha256=hashlib.sha256(world.read_bytes()).hexdigest(),
                sensor_model='Category C local body-flow/gyro + area occupancy + planar contact',
                fixture='Only Scout 0 mobile; static obstacles and stationary peer' if not unknown else 'Bounded moving-obstacle model: contact unsupported')


if __name__ == '__main__':
    p = argparse.ArgumentParser();p.add_argument('--enable-prototype', action='store_true', required=True)
    p.add_argument('--output-root', type=Path, required=True)
    p.add_argument('--case', choices=['front', 'rear', 'front_reset_contact', 'rear_reset_contact', 'unknown_conservative', 'near_peer_conservative'])
    a = p.parse_args()
    cases = [a.case] if a.case else ['front', 'rear', 'front_reset_contact', 'rear_reset_contact', 'unknown_conservative', 'near_peer_conservative']
    result = dict(classification='NOT_RESEARCH_DATA; ACTUAL_STAGE4_BASELINE_EPISODES',
                  episodes=[episode(name, a.output_root) for name in cases])
    result['pass_count'] = sum(len(e['checks']) for e in result['episodes'])
    a.output_root.mkdir(parents=True, exist_ok=True)
    (a.output_root / 'results.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(len(cases), 'physical episodes', result['pass_count'], 'checks PASS')
