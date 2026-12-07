"""Run independent regression experiments on each exact PR parent and candidate."""
from pathlib import Path
import subprocess,sys,json,tempfile,os,contextlib
folder=Path(__file__).parent
rows=json.loads((folder/'specs.json').read_text())
summary=Path(os.environ['GITHUB_STEP_SUMMARY']).open('a')
problems=[]
def git(*args):
 return subprocess.check_output(['git',*args],text=True)
def pkg_version():return git('rev-parse','HEAD:package-lock.json')
installed=pkg_version()
def checkout(sha):
 git('switch','--quiet','--detach',sha)
 assert pkg_version()==installed, 'installed lockfile differs'
@contextlib.contextmanager
def replace(path,content):
 path=Path(path)
 old=path.read_text() if path.exists() else None
 path.write_text(content)
 try:yield
 finally:
  if old is None:path.unlink()
  else:path.write_text(old)
def test(n,side,label,files,pattern=None):
 with tempfile.TemporaryDirectory() as temp:
  report=Path(temp)/'result.json'
  argv=['node_modules/.bin/vitest','run','--maxWorkers=2','--bail=0','--sequence.shuffle','--sequence.seed=38421','--reporter=json','--outputFile='+str(report),*files]
  if pattern: argv+=['-t',pattern]
  proc=subprocess.run(argv,text=True,capture_output=True,timeout=180)
  if not report.exists():raise RuntimeError(proc.stdout[-500:]+proc.stderr[-500:])
  d=json.loads(report.read_text())
  failures=[]
  for f in d['testResults']:
   assert f['assertionResults'],(f['name'],f.get('message','')[:500])
   failures.extend(t['fullName'] for t in f['assertionResults'] if t['status']=='failed')
  assert not proc.returncode or failures
  assert failures or d['numPassedTests']
  record=dict(n=n,side=side,sha=rows[n][side],label=label,files=files,passed=d['numPassedTests'],failed=len(failures),examples=failures[:4])
  print('PROVIDER_RESULT '+json.dumps(record),flush=True)
  print(f"| {side} | {label} | {record['passed']} | {record['failed']} |",file=summary,flush=True)
  return bool(failures)

selected=sys.argv[1:]
refs={rows[n][side] for n in selected for side in ['head','base']}
git('fetch','--quiet','--depth=1','--no-tags','origin',*sorted(refs))
print("Each unmodified baseline should pass. The other rows deliberately introduce one defect per run. A failure counts as a detection. The logs give representative failing assertions. For the product fixes, the parent run uses the new regression cases with the parent’s production code. All runs share the same dependency lockfile and use shuffle seed 38421.",file=summary)
for n in selected:
 row=rows[n]
 print(f"\n## #{n}\n\nParent \x60{row['base']}\x60 · PR \x60{row['head']}\x60\n\n| Side | Experiment | Passed | Failed |\n| --- | --- | --- | --- |",file=summary)
 for side in ['base','head']:
  checkout(row[side])
  probes=[p for p in row['probes'] if p[side+'_files']]
  if not probes:
   assert side=='base' and n in ['12952','13000']
   path=row['probes'][0]['head_files'][0]
   pattern={'12952':'revised usage on error after billing|prices partial terminal usage','13000':None}[n]
   with replace(path,git('show',row['head']+':'+path)):
    if not test(n,side,'Regression cases from PR', [path],pattern):problems.append('new cases passed on parent '+n)
   continue
  files=sorted(set(f for p in probes for f in p[side+'_files']))
  if test(n,side,'Baseline',files):problems.append('baseline failure '+n+' '+side)
  for probe in probes:
   source=Path(probe['file']).read_text()
   assert source.count(probe['from'])==1
   with replace(probe['file'],source.replace(probe['from'],probe['to'])):
    pattern='completion grace' if side=='head' and probe['name'].startswith('Keep the first speech completion timer') else None
    detected=test(n,side,probe['name'],probe[side+'_files'],pattern)
   if side=='head' and not detected:problems.append(n+' '+probe['name'])
if problems:raise RuntimeError(problems)

