"""Default headless launcher for any certification/regression/batch Python script."""
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src/swarm_simulate'))
sys.path.insert(0, str(ROOT / 'tests'))
from simulation_execution import install_automated_default

if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit('Usage: python -B tests/run_automated.py SCRIPT [arguments]')
    script = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(script.parent))
    sys.argv = [str(script), *sys.argv[2:]]
    install_automated_default()
    runpy.run_path(str(script), run_name='__main__')
