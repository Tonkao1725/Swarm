"""Opted-in engineering characterization; no research parameters are changed."""
from pathlib import Path
import argparse, dataclasses, hashlib, json, math, sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))


def plain(value):
    if dataclasses.is_dataclass(value):
        return {f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in sorted(value.items(), key=lambda x: str(x[0]))}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, set):
        return sorted((plain(v) for v in value), key=lambda v: json.dumps(v,sort_keys=True))
    if isinstance(value, (str, int, bool)) or value is None:
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if hasattr(value, 'getstate'):
        return plain(value.getstate())
    if hasattr(value, '__dict__'):
        return plain(vars(value))
    raise TypeError(type(value))


def run_case(case, folder, enabled):
    import simulation_execution as irsim
    from energy_sensor import EnergyEndpoint, RandomEndpointEnergySensor
    from swarm_baseline import BaselineSwarmRunner
    from world_builder import build_runtime_world
    folder.mkdir(parents=True, exist_ok=True)
    endpoints = tuple(EnergyEndpoint(*e) for e in case['endpoints'])
    world = folder / 'world.yaml'
    build_runtime_world(base_world_path=ROOT/'config/robot_world.yaml', runtime_world_path=world,
                        active_energy=endpoints[0])
    env = irsim.make(str(world))
    frames = []
    sensor_config = dict(detection_radius_m=.20, random_seed=1, line_of_sight_margin_m=.03,
        visible_marker_radius_m=.12, guidance_threshold=.001, collect_threshold=.90,
        light_range_scale_m=4.5, blocked_light_factor=0., diffuse_guidance_threshold=.003,
        maximum_diffuse_guidance_distance_m=7., angular_exponent=2., ambient_light=0.)
    kwargs = dict(seed=case['seed'], scout_count=3, duration_s=case['duration_s'], trip_count=3,
        render_enabled=False, mission_mode='research', nest_energy_target=case['target'],
        harvest_payload_target=1., internal_energy_capacity=3., initial_internal_energy=case['energy'],
        energy_cost_per_encoder_distance=.01, working_memory_enabled=case['wm'],
        experience_memory_enabled=case['em'])
    if enabled:
        kwargs['development_task_observation'] = True
    runner = BaselineSwarmRunner(env=env, run_dir=folder,
        energy_sensor=RandomEndpointEnergySensor(endpoints=endpoints, **sensor_config), **kwargs)
    original = runner._command_for
    def record(scout, sensor):
        before = plain(scout)
        result = original(scout, sensor)
        frames.append(dict(time_s=float(env.time), scout_id=scout.scout_id,
            command=list(result[:3]), before=before, after=plain(scout),
            nest_energy=runner.nest_energy))
        return result
    runner._command_for = record
    step = env.step
    physics = []
    def record_step(commands, **kw):
        step(commands, **kw)
        physics.append(dict(time_s=float(env.time), commands=plain(commands),
            validation_only=[dict(state=r._state.tolist(), collision=bool(r.collision),
                                  stopped=bool(r.stop_flag)) for r in env.robot_list]))
    env.step = record_step
    try:
        summary = runner.run()
        final = [plain(s) for s in runner.scouts]
    finally:
        env.end()
    # Paths/run labels are validation metadata, not behavioral evidence.
    summary.pop('run_id', None)
    artifacts = {p.name: p.read_text(encoding='utf8') for p in sorted(folder.glob('*.csv'))}
    for key in artifacts:
        artifacts[key] = artifacts[key].replace(folder.name, '<RUN>')
    return dict(case=case, sensor_config=sensor_config, runner_config={k:v for k,v in kwargs.items()
        if k != 'development_task_observation'}, world_sha256=hashlib.sha256(world.read_bytes()).hexdigest(),
        frames=frames, physics=physics, final=final, summary=summary, csv=artifacts)


CASES = [dict(name=n, endpoints=e, seed=s, duration_s=d, target=t, energy=b, wm=w, em=m)
    for n,e,s,d,t,b,w,m in [
    ('local_explore', [('FAR',11.875,11.875,.1)],7,4.,6,3.,False,False),
    ('harvest_delivery', [('HOME',1.,1.,.5)],2,3.,6,2.,False,False),
    ('target_priority', [('HOME',1.,1.,1.)],2,3.,1,3.,False,False),
    ('all_depleted', [('FAR',11.875,11.875,.1)],7,2.,6,0.,False,False),
    ('wm_cycle', [('HOME',1.,1.,.5)],2,3.,6,2.,True,False),
    ('em_cycle', [('HOME',1.,1.,.5)],2,3.,6,2.,True,True),
    ('source_tie', [('FIRST',1.,1.,.5),('SECOND',1.,1.,.7)],2,1.,6,3.,False,False),
    ]]


def main():
    p=argparse.ArgumentParser();p.add_argument('--enable-prototype',action='store_true')
    p.add_argument('--mode',choices=['reference','default','stage1'],required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if not a.enable_prototype:p.error('Explicit --enable-prototype required')
    trace=[run_case(c,a.output.parent/(a.output.stem+'_artifacts')/c['name'],a.mode=='stage1') for c in CASES]
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(trace,indent=2,sort_keys=True),encoding='utf8')
    print(a.mode,len(trace),'cases',hashlib.sha256(a.output.read_bytes()).hexdigest())


if __name__=='__main__':main()
