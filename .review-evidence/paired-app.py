import os
from pathlib import Path
import subprocess
import json
import re
import sys

folder=Path(__file__).resolve().parent
number=sys.argv[1]
metadata=folder/'revisions.json' if 'GITHUB_WORKSPACE' in os.environ else folder.parent/'sync/stage.json'
row=json.loads(metadata.read_text())['rows'][number]
repo=Path(os.environ.get('GITHUB_WORKSPACE',folder.parent/'web-check'))
app=repo/'src/app'
before=row['base']
after=row['sha']
output=folder/('pr-'+number)
output.mkdir(exist_ok=True)
os.environ.update(NO_COLOR='1')
if 'GITHUB_WORKSPACE' not in os.environ:
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(folder.parent/'playwright')
def git(*args):return subprocess.check_output(['git',*args],text=True,cwd=repo).strip()

def changed_tests():
    paths=git('diff','--name-only',before,after,'--','src/app/src').splitlines()
    return [path.removeprefix('src/app/') for path in paths if re.search(r'\.(test|browser)\.tsx?$',path)]

def match(test):
    path=Path(test)
    name=path.name.split('.')[0]
    for ext in ['.ts','.tsx']:
        candidate=path.parent/(name+ext)
        if (app/candidate).exists():return str(candidate)

def groups(tests):
    return [
      ('jsdom',[test for test in tests if '.test.' in test and (app/test).exists()]),
      ('chromium',[test for test in tests if '.browser.' in test and (app/test).exists()]),
    ]

def run(rev,kind,tests,product):
    destination=output/rev/kind
    destination.mkdir(parents=True,exist_ok=True)
    report=destination/'cases.json'
    cov=destination/'v8'
    args=[str(repo/'node_modules/.bin/vitest'),'run',*tests,'--bail=0','--maxWorkers=2','--sequence.shuffle','--sequence.seed=54421','--reporter=json','--reporter=default','--outputFile='+str(report),'--coverage','--coverage.reporter=json','--coverage.reportsDirectory='+str(cov)]
    args+=['--coverage.include='+f for f in product]
    if kind=='chromium':args+=['--config','vitest.browser.config.ts']
    print(rev[:8],kind,'testing',len(tests),'suites; measuring',len(product),'files',flush=True)
    with (destination/'vitest.log').open('w') as stream:
        result=subprocess.run(args,cwd=app,stdout=stream,stderr=subprocess.STDOUT)
    assert result.returncode==0,(rev,kind,result.returncode)
    count=json.loads(report.read_text())['numPassedTests']
    print(rev[:8],kind,'passed',count,flush=True)

tests=changed_tests()
assert git('rev-parse',before+':package-lock.json')==git('rev-parse',after+':package-lock.json')
git('switch','-q','--detach',before)
product=sorted(set(p for test in tests if (p:=match(test))))
for name in product:
    path='src/app/'+name
    assert git('rev-parse',before+':'+path)==git('rev-parse',after+':'+path)
spec=dict(before=before,after=after,tests=tests,product=product)
(output/'spec.json').write_text(json.dumps(spec,indent=2)+'\n')
for rev in (before,after):
    git('switch','-q','--detach',rev)
    for kind,paths in groups(tests):
        if paths:run(rev,kind,paths,product)
