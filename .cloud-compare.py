import json,os,subprocess,tempfile,sys
from pathlib import Path

out=Path(os.environ['RUNNER_TEMP'])/'comparison'
out.mkdir(exist_ok=True)
refs=json.loads(Path('.cloud-inputs.json').read_text())
notes=[]
def say(text):
 print(text,flush=True);notes.append(text)
src=['src/providers/vercel.ts','src/util/cloud.ts']
suite=['test/providers/vercel.test.ts','test/providers/vercel.sdk.test.ts','test/providers/cloud-env-schema.test.ts','test/util/cloud.test.ts']
cases=[
  ('Prefer streaming over the configured response schema',src[0],'config.streaming && !config.responseSchema','config.streaming','generates structured output through the SDK|prefers a strict schema to streaming'),
  ('Drop a billed cost of zero',src[0],'cost >= 0','cost > 0','reads the billed gateway cost'),
  ('Discard the saved Anthropic temperature',src[1],'return parseCloudProvider(id, body.config);','const p = parseCloudProvider(id, body.config); if (p.env) delete p.env.ANTHROPIC_TEMPERATURE; return p;','retains parsed temperature|sends saved temperature'),
  ('Return an unqualified UUID as a provider path',src[1],'return `${CLOUD_PROVIDER_PREFIX}${provider}`;','return provider;',None),
]
def git(*args): return subprocess.check_output(['git',*args],text=True).strip()
snapshots={}
for label in ['parent','pr']:
 sha=refs[label];git('switch','-q','--detach',sha)
 assert not git('status','--porcelain')
 say(label+' at '+sha+' with tree '+git('rev-parse','HEAD^{tree}'))
 inputs=[f for f in suite if Path(f).exists()]
 folder=out/label
 folder.mkdir(exist_ok=True)
 stats={'sha':sha,'inputs':inputs,'checks':[]}
 def run(args,path):
  cmd=['node','node_modules/vitest/vitest.mjs','run','--maxWorkers=1','--sequence.shuffle','--sequence.seed=54421','--reporter=json','--outputFile='+str(path),*inputs,*args]
  rv=subprocess.run(cmd,check=False)
  data=json.loads(path.read_text());fails=[b for r in data['testResults'] for b in r['assertionResults'] if b['status']=='failed']
  assert rv.returncode==int(bool(fails)) and data['numFailedTests']==len(fails)
  return data['numPassedTests'],fails
 n,fail=run(['--coverage','--coverage.reporter=json','--coverage.reportsDirectory='+str(folder/'coverage')]+['--coverage.include='+f for f in src],folder/'control.json')
 assert not fail and n>0
 say(str(n)+' cases passed in '+', '.join(inputs))
 stats['passed']=n
 for ix,(name,file,before,after,pattern) in enumerate(cases,1):
  text=Path(file).read_text();assert text.count(before)==1
  say(name+' in '+file+' from '+repr(before)+' to '+repr(after))
  try:
   Path(file).write_text(text.replace(before,after))
   n,fail=run(['-t',pattern] if pattern else [],folder/('mutation-'+str(ix)+'.json'))
   assert fail
   stats['checks'].append([c['fullName'] for c in fail])
   say('Failing assertions for '+name)
   for r in fail:say('- '+r['fullName'])
  finally:
   Path(file).write_text(text)
 snapshots[label]=stats
assert not git('status','--porcelain')
def positions(folder,file):
 report=json.loads((out/folder/'coverage/coverage-final.json').read_text())
 r=next(row for f,row in report.items() if f.endswith('/'+file))
 def loc(item):
  return tuple(item[pos][field] for pos in ('start','end') for field in ('line','column'))
 return {
  'lines':set(r['statementMap'][i]['start']['line'] for i,n in r['s'].items() if n),
  'branches':set((*loc(r['branchMap'][i]['loc']),r['branchMap'][i]['type'],idx) for i,ns in r['b'].items() for idx,n in enumerate(ns) if n),
  'functions':set(loc(r['fnMap'][i]['loc']) for i,n in r['f'].items() if n),
 }
snapshots['coverage']={}
for file in src:
 a=positions('parent',file);b=positions('pr',file)
 diff={k:dict(before=len(a[k]),after=len(b[k]),gained=sorted(b[k]-a[k]),lost=sorted(a[k]-b[k])) for k in a}
 snapshots['coverage'][file]=diff
 for k,v in diff.items():say(file+' '+k+' hit '+str(v['before'])+' → '+str(v['after'])+', gaining '+str(len(v['gained']))+' and losing '+str(len(v['lost'])))
(out/'summary.json').write_text(json.dumps(snapshots,indent=2))
with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:print('\n\n'.join(notes),file=f)

