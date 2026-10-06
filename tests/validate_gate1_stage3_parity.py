"""Run the unchanged accepted characterization through each migration mode."""
from pathlib import Path
import argparse
import hashlib
import json
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from validate_gate1_stage0_stage1 import CASES, run_case

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--enable-prototype', action='store_true')
    p.add_argument('--mode', choices=['default', 'stage1', 'stage2', 'stage3'], required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if not a.enable_prototype:
        p.error('Explicit --enable-prototype required')
    import swarm_baseline
    historical = swarm_baseline.BaselineSwarmRunner
    def build(**kw):
        if a.mode in ('stage2', 'stage3'):
            kw['development_environment_accounting'] = True
        if a.mode == 'stage3':
            kw['development_task_transactions'] = True
        return historical(**kw)
    swarm_baseline.BaselineSwarmRunner = build
    trace = [run_case(c, a.output.parent / (a.output.stem + '_artifacts') / c['name'], a.mode != 'default') for c in CASES]
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(trace, indent=2, sort_keys=True), encoding='utf8')
    reference = ROOT / 'results/gate1_stage0_stage1_v1/reference03.json'
    assert a.output.read_bytes() == reference.read_bytes(), 'Stage 3 historical parity divergence: STOP'
    print(a.mode, len(trace), 'cases BYTE-IDENTICAL', hashlib.sha256(a.output.read_bytes()).hexdigest())
