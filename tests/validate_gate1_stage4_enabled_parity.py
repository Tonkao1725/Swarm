"""Accepted characterization with Stage 4 enabled and real local sensing.

The recording bridge records resolve_once at the old harness's public command
record site; it never replans or recomputes a proposal.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
from validate_gate1_stage0_stage1 import CASES, run_case
import swarm_baseline


def run(output):
    historical = swarm_baseline.BaselineSwarmRunner
    boundaries = []
    def build(**kw):
        kw.update(development_environment_accounting=True, development_task_transactions=True,
                  development_recovery_guard=True)
        runner = historical(**kw)
        runtime = runner._recovery_runtime()
        resolve = runtime.resolve_one
        current = []
        def retrieve(scout, sensor): return resolve(*current[0])
        runner._command_for = retrieve
        def record_resolution(item, applied):
            current[:] = [(item, applied)]
            boundaries.append(dict(scout_id=item[0].scout_id, time_s=float(runner.env.time),
                                   status=applied.status.value, task_progress_allowed=applied.task_progress_allowed))
            return runner._command_for(item[0], None)
        runtime.resolve_one = record_resolution
        return runner
    swarm_baseline.BaselineSwarmRunner = build
    try:
        trace = [run_case(case, output.parent / (output.stem + '_artifacts') / case['name'], True) for case in CASES]
    finally:
        swarm_baseline.BaselineSwarmRunner = historical
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(trace, indent=2, sort_keys=True), encoding='utf-8')
    (output.parent / (output.stem + '_permissions.json')).write_text(json.dumps(boundaries, indent=2), encoding='utf-8')
    assert all(x['task_progress_allowed'] for x in boundaries), 'Fixture has guard intervention; investigate before claiming parity'
    reference = ROOT / 'results/gate1_stage0_stage1_v1/reference03.json'
    assert output.read_bytes() == reference.read_bytes(), 'No-intervention parity divergence'
    print('Stage 4 enabled', len(trace), 'cases BYTE-IDENTICAL', hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == '__main__':
    p = argparse.ArgumentParser();p.add_argument('--enable-prototype', action='store_true', required=True)
    p.add_argument('--output', type=Path, required=True);a = p.parse_args();run(a.output)
