"""Reuse unchanged Stage 4 physical witnesses with Stage 5's explicit opt-in."""
import argparse
import json
from pathlib import Path
import validate_gate1_stage4_physical as stage4


def run(root):
    original = stage4.BaselineSwarmRunner
    class Stage5Runner(original):
        def __init__(self, **kwargs):
            kwargs['development_wm_local_motion'] = True
            super().__init__(**kwargs)
    stage4.BaselineSwarmRunner = Stage5Runner
    try:
        episodes = [stage4.episode(name, root) for name in ('front', 'rear', 'front_reset_contact',
                    'rear_reset_contact', 'unknown_conservative', 'near_peer_conservative')]
    finally:
        stage4.BaselineSwarmRunner = original
    for episode in episodes:
        preceding = (0., 0., 0.)
        for row in episode['rows']:
            memory = row['wm']
            pose = (memory['x_m'], memory['y_m'], memory['heading_rad'])
            if not row['task_committed']:
                assert pose == preceding, (episode['case'], row['time_s'], 'guard motion entered task WM')
                assert memory['validity'] == 'WM_VALID', 'known guard interval triggered uncertainty'
            preceding = pose
        episode['checks']['stage5_guard_motion_quarantined'] = True
        episode['checks']['stage5_no_guard_uncertainty'] = True
    return dict(classification='STAGE5_ENABLED_FROZEN_STAGE4_PHYSICAL_FIXTURES_NOT_RESEARCH_DATA',
                episodes=episodes, pass_count=sum(len(e['checks']) for e in episodes), fail_count=0)


if __name__ == '__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output-root', type=Path, required=True); a=p.parse_args()
    result=run(a.output_root); a.output_root.mkdir(parents=True, exist_ok=True)
    (a.output_root/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True),encoding='utf8')
    print(len(result['episodes']), 'Stage5 physical episodes', result['pass_count'], 'checks PASS')
