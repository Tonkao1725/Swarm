"""Execute unchanged regressions while redirecting only generated artifacts.

Assertions, imports, source/config reads and simulator behavior remain original.
This keeps earlier output and controlled runtime-world files untouched.
"""
from pathlib import Path
import argparse,json,runpy,sys
ROOT=Path(__file__).resolve().parents[1]


class Subdirectory:
    def __init__(self,name,output,redirect_runtime=False):
        self.name=name;self.output=output;self.redirect_runtime=redirect_runtime
    def __truediv__(self,key):
        if (self.name=='config' and self.redirect_runtime and key=='robot_world_runtime_controlled_target1.yaml') or (
                self.name=='docs' and key=='sensor_recovery_architecture_v1_evidence.json'):
            self.output.mkdir(parents=True,exist_ok=True)
            return self.output/key
        return ROOT/self.name/key


class ReadRoot:
    def __init__(self,output,redirect_runtime=False):self.output=output;self.redirect_runtime=redirect_runtime
    def __fspath__(self):return str(ROOT)
    def __truediv__(self,key):
        parts=Path(key).parts
        if len(parts)>1 and parts[0] in ('docs','config','results'):
            value=self/parts[0]
            for part in parts[1:]:value=value/part
            return value
        if key=='results':return self.output/'results'
        if key in ('config','docs'):return Subdirectory(key,self.output,self.redirect_runtime)
        return ROOT/key


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--test',required=True)
    a,remaining=p.parse_known_args()
    test=ROOT/'tests'/a.test
    if test.parent!=ROOT/'tests' or not test.is_file():p.error('An existing repository test is required')
    namespace=runpy.run_path(str(test),run_name='isolated_stage4_checkpoint_regression')
    output=ROOT/'results/gate1_stage4_v1/regressions'/test.stem
    if 'main' not in namespace:
        result=namespace['run']()
        output.mkdir(parents=True,exist_ok=True)
        (output/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
        print(len(result.get('checks',{})),'checks PASS')
        raise SystemExit(0)
    main=namespace['main']
    proxy=ReadRoot(output,test.name=='validate_baseline_termination_architecture.py')
    for key in ('ROOT','PROJECT_ROOT'):
        if key in main.__globals__:main.__globals__[key]=proxy
    sys.argv=[str(test)]+remaining
    result=main()
    raise SystemExit(result or 0)
