"""Real Stage 5 runner episodes; poison affects local values, never validation."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from energy_sensor import EnergyEndpoint, RandomEndpointEnergySensor
from swarm_baseline import BaselineSwarmRunner
from world_builder import build_runtime_world
from wm_motion_sim import WorkingMemoryMotionComposer
from c2_working_memory import CycleWorkingMemory


class PoisonComposer(WorkingMemoryMotionComposer):
    def close_batch(self):
        super().close_batch()
        if self._interval_id == 1:
            sample = self._samples[0]
            self._samples[0] = replace(sample, body=replace(sample.body, valid=False))


class MissingComposer(WorkingMemoryMotionComposer):
    def close_batch(self):
        super().close_batch()
        if self._interval_id == 1:
            self._samples[0] = None


def episode(root, seed, *, poison=False, harvest=False, return_fixture=False):
    import simulation_execution as irsim
    folder = root / ('local_return' if return_fixture else 'missing_harvest' if poison == 'missing' else 'poison_harvest' if poison else
                     'home_restart' if harvest else f'seed_{seed}')
    folder.mkdir(parents=True, exist_ok=True)
    endpoint = EnergyEndpoint('SOURCE', 1. if harvest else 11.875, 1. if harvest else 11.875, .5)
    world = folder / 'world.yaml'
    build_runtime_world(base_world_path=ROOT / 'config/robot_world.yaml', runtime_world_path=world,
                        active_energy=endpoint)
    env = irsim.make(str(world))
    sensor = RandomEndpointEnergySensor(endpoints=(endpoint,), detection_radius_m=.20, random_seed=1,
        line_of_sight_margin_m=.03, visible_marker_radius_m=.12, guidance_threshold=.001,
        collect_threshold=.90, light_range_scale_m=4.5, blocked_light_factor=0.,
        diffuse_guidance_threshold=.003, maximum_diffuse_guidance_distance_m=7.,
        angular_exponent=2., ambient_light=0.)
    runner = BaselineSwarmRunner(env=env, run_dir=folder, energy_sensor=sensor, seed=seed,
        scout_count=2, duration_s=.6 if return_fixture else .4 if harvest else .6, trip_count=3, render_enabled=False,
        mission_mode='research', nest_energy_target=99, working_memory_enabled=True,
        experience_memory_enabled=harvest, development_task_observation=True,
        development_environment_accounting=True, development_task_transactions=True,
        development_recovery_guard=True, development_recovery_static_fixture=True,
        development_wm_local_motion=True)
    runner.scouts[1].phase = "COMPLETE"  # stationary existing spawn; static fixture declaration
    if return_fixture:
        synthesize = runner._synthesize_task_observation
        def no_home_presence(sensor):
            observation = synthesize(sensor)
            return replace(observation, home=replace(observation.home, nest_presence=False))
        runner._synthesize_task_observation = no_home_presence
    if harvest:
        runner.scouts[0].phase = 'HARVEST'
        runner.scouts[0].harvest_resource_id = 'SOURCE'
        runner.scouts[0].carried_harvest_energy = .98
    # Only the local WM source is poisoned; metrics/energy remain independent.
    original = CycleWorkingMemory.update_executed_motion
    def forbidden_legacy(self, **kwargs):
        if getattr(self, 'local_motion', False):
            raise AssertionError('GT/scalar WM fallback')
        return original(self, **kwargs)
    observed = []
    original_record = runner._recovery_runtime().record_after_physics
    def record(scout):
        if scout.scout_id != 0:
            return original_record(scout)
        observed.append(dict(time_s=float(env.time), phase=scout.phase,
            cycle=scout.cycle_id, wm_cycle=scout.working_memory.cycle_id,
            validity=scout.working_memory.validity,
            route=scout.working_memory.snapshot_route(),
            published=scout.em_frozen_outbound_route))
        original_record(scout)
        if return_fixture and .09 < float(env.time) < .11:
            # Controlled Return transition with locally unavailable Home presence;
            # all motion/WM state is genuinely produced by the prior valid step.
            scout.phase = 'RETURN_HOME'
    runner._recovery_runtime().record_after_physics = record
    composer = MissingComposer if poison == 'missing' else PoisonComposer if poison else WorkingMemoryMotionComposer
    try:
        with patch('wm_motion_sim.WorkingMemoryMotionComposer', composer), \
             patch.object(CycleWorkingMemory, 'update_executed_motion', forbidden_legacy):
            summary = runner.run()
    finally:
        env.end()
    motion = [json.loads(x) for x in (folder / 'development_wm_motion_trace.jsonl').read_text().splitlines()]
    checks = dict(no_crash=True, no_scalar_gt_fallback=True,
        exact_completed_interval_binding=all(r['observation'] is None or
            r['expected'] == r['observation']['interval'] for r in motion),
        no_uncertified_publication=all(r['published'] is None for r in observed if r['validity'] == 'WM_UNCERTAIN'))
    if harvest:
        checks['harvest_complete_exercised'] = 'HARVEST_COMPLETE' in (folder / 'swarm_events.csv').read_text()
        # In-memory route is a tuple list; the comparison below does not depend
        # on JSON normalization.
        checks['canonical_delivery_new_cycle'] = any(r['cycle'] == 2 and r['validity'] == 'WM_VALID' and
                                                    r['route'] == [(0., 0.)] for r in observed)
        if poison:
            checks['invalid_harvest_interval_uncertain'] = observed[0]['validity'] == 'WM_UNCERTAIN'
            checks['home_alone_does_not_heal'] = observed[1]['validity'] == 'WM_UNCERTAIN'
            checks['uncertain_route_snapshot_withheld'] = observed[0]['published'] is None
        else:
            checks['valid_route_snapshot_preserved'] = observed[0]['published'] == [(0., 0.)]
    else:
        checks['valid_local_wm_evolves'] = any(sum(abs(v) for v in r['estimate']) > 0. for r in motion)
        checks['all_samples_classified'] = all(r['validity'] in ('WM_VALID', 'WM_UNCERTAIN') for r in motion)
        if return_fixture:
            checks['actual_loop_return_reads_migrated_wm'] = runner.scouts[0].working_memory.read_count > 0
            checks['actual_loop_wm_heading_command'] = 'WM_RETRACE_TURN_45' in (folder/'swarm_trajectory.csv').read_text()
    assert all(checks.values()), checks
    return dict(seed=seed, poison=poison, harvest_fixture=harvest, controlled_return_fixture=return_fixture, checks=checks,
                summary=summary, local_motion=motion, observations=observed,
                natural_uncertainty_count=sum(r['validity'] == 'WM_UNCERTAIN' for r in motion) if not poison else None)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--output-root', type=Path, required=True)
    p.add_argument('--fresh', action='store_true'); a = p.parse_args()
    results = [episode(a.output_root, seed) for seed in range(31, 37)] if a.fresh else [
        episode(a.output_root, 7, harvest=True), episode(a.output_root, 7, poison=True, harvest=True),
        episode(a.output_root, 7, poison='missing', harvest=True), episode(a.output_root, 7, return_fixture=True)]
    a.output_root.mkdir(parents=True, exist_ok=True)
    result = dict(classification='DEVELOPMENT_FIXTURES_NOT_RESEARCH_DATA', episodes=results,
                  pass_count=sum(len(r['checks']) for r in results), unexpected_fail_count=0)
    (a.output_root / 'results.json').write_text(json.dumps(result, indent=2, sort_keys=True), encoding='utf8')
    print(len(results), 'episodes', result['pass_count'], 'checks PASS')
