"""No-window construction and deterministic scientific parity, offscreen visual oracle."""
import argparse
import functools
import json
import hashlib
import os
import runpy
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/swarm_simulate'))
import simulation_execution as execution
from validate_gate1_stage0_stage1 import CASES,run_case


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output-root',type=Path,required=True)
    out=parser.parse_args().output_root;out.mkdir(parents=True,exist_ok=True)
    from irsim.env import env_config,env_base
    import matplotlib.pyplot as plt
    checks={}
    original=(env_config.EnvPlot,env_base.KeyboardControl,env_base.MouseControl)
    with patch.object(env_config,'EnvPlot',side_effect=AssertionError('plot initialized')), \
         patch.object(env_base,'KeyboardControl',side_effect=AssertionError('keyboard initialized')), \
         patch.object(env_base,'MouseControl',side_effect=AssertionError('mouse initialized')), \
         patch.object(plt,'figure',side_effect=AssertionError('figure initialized')), \
         patch.object(plt,'subplots',side_effect=AssertionError('axes initialized')), \
         patch.object(plt,'gcf',side_effect=AssertionError('GUI figure requested')):
        headless=[run_case(c,out/'headless'/c['name'],False) for c in CASES]
        checks['headless_no_plot_input_or_figure_initialization']=True
    checks['constructor_substitutions_restored']=original==(env_config.EnvPlot,env_base.KeyboardControl,env_base.MouseControl)
    # Exercise real visual constructors/rendering on Agg so this automated
    # regression itself never opens an OS window. Manual factory uses the original
    # interactive backend outside this test's explicit backend override.
    raw_step=env_base.EnvBase.step
    rendered=[]
    def visual_step(env,*args,**kwargs):
        result=raw_step(env,*args,**kwargs);env.render(interval=.000001);rendered.append(env.time)
        return result
    factory=execution.make
    with patch.object(execution,'_visual_backend','Agg'), \
         patch.object(execution,'make',functools.partial(factory,headless=False)), \
         patch.object(env_base.EnvBase,'step',visual_step):
        visual=[run_case(c,out/'visual_offscreen'/c['name'],False) for c in CASES]
    checks['explicit_visual_path_runs_real_rendering_offscreen']=bool(rendered)
    checks['headless_visual_scientific_traces_equal']=headless==visual
    for left,right in zip(headless,visual):checks['scientific_parity_'+left['case']['name']]=left==right
    fixture=out/'legacy_probe.py'
    fixture.write_text("import irsim\nfrom unittest.mock import patch\nimport matplotlib.pyplot as plt\nwith patch.object(plt,'subplots',side_effect=AssertionError('GUI')):\n    e=irsim.make("+repr(str(ROOT/'config/robot_world.yaml'))+")\n    assert e._env_plot.fig is None and not e.display\n    e.end()\n")
    result=subprocess.run([sys.executable,'-B',str(ROOT/'tests/run_automated.py'),str(fixture)],capture_output=True,text=True)
    checks['legacy_automated_launcher_defaults_headless']=result.returncode==0
    (out/'legacy_probe.log').write_text(result.stdout+result.stderr)
    with patch.object(execution,'_make',return_value='manual') as raw,patch.object(execution,'_visual_backend','Agg'):
        checks['manual_display_true_dispatch_available']=execution.make('world',display=True)=='manual' and raw.call_args.kwargs['display']
    run_id='headless_execution_'+hashlib.sha256(str(out.resolve()).encode()).hexdigest()[:10]
    runtime=ROOT/'config'/f'robot_world_runtime_{run_id}.yaml'
    assert not runtime.exists(), 'Preserve any pre-existing runtime fixture'
    with patch.dict(os.environ,{'FORAGING_SEED':'31','SWARM_EXPERIMENT_MODE':'baseline',
            'SWARM_SCOUT_COUNT':'3','SWARM_MISSION_MODE':'research','SWARM_SIM_DURATION_S':'.4',
            'SWARM_RESULTS_ROOT':str(out.resolve()/'main_probe'),'SWARM_RUN_ID':run_id,
            'FAST_HEADLESS_RESEARCH_MODE':'0','NEST_ENERGY_TARGET':'3'}):
        os.environ.pop('IRSIM_RENDER',None)
        with patch.object(plt,'subplots',side_effect=AssertionError('main GUI')), \
                patch.object(plt,'figure',side_effect=AssertionError('main GUI')), \
                patch.object(plt,'gcf',side_effect=AssertionError('main GUI')):
            namespace=runpy.run_path(str(ROOT/'main.py'),run_name='headless_entrypoint_probe')
            rc=namespace['main']()
    checks['main_default_no_gui_and_scientific_logs_preserved']=(rc==0 and not runtime.exists()
        and (out/'main_probe'/run_id/'swarm_summary.json').is_file()
        and (out/'main_probe'/run_id/'swarm_trajectory.csv').is_file())
    report=dict(checks=checks,pass_count=sum(checks.values()),fail_count=sum(not v for v in checks.values()),
                cases=7,rendered_steps=len(rendered),headless=headless,visual_offscreen=visual,
                limitation='Visual oracle uses real IR-SIM drawing on Agg; no automated OS GUI is created.')
    (out/'results.json').write_text(json.dumps(report,indent=2,sort_keys=True))
    print(report['pass_count'],'PASS',report['fail_count'],'FAIL')
    assert all(checks.values()),checks

if __name__=='__main__':main()
