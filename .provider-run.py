import subprocess,sys,json,os
from pathlib import Path
inputs=json.loads(Path(os.environ['RUNNER_TEMP'],'provider.json').read_text())
tip,suites=inputs[int(sys.argv[1])]
subprocess.run(['git','switch','-q','--detach',tip],check=True)
assert not subprocess.check_output(['git','status','--porcelain'])
print('Testing '+tip,flush=True)
subprocess.run(['node','node_modules/vitest/vitest.mjs','run','--maxWorkers=2','--reporter=verbose','--sequence.shuffle','--sequence.seed=54421',*suites],check=True)
