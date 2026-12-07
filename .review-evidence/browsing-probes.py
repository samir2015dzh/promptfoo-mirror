from pathlib import Path
import subprocess,json,os

dest=Path(__file__).resolve().parent/'pr-12892'
batch=json.loads((dest/'spec.json').read_text())
repo=Path(os.environ.get('GITHUB_WORKSPACE',dest.parents[1]/'web'))
app=repo/'src/app'
os.environ.update(NO_COLOR='1')
if 'GITHUB_WORKSPACE' not in os.environ:
    os.environ['PLAYWRIGHT_BROWSERS_PATH']=str(dest.parents[1]/'playwright')
media='src/pages/media/Media'
history='src/pages/model-audit/stores/useModelAuditHistoryStore'
results='src/pages/eval/components/ResultsView'
downloads='src/pages/eval/components/DownloadMenu'
probes=[
  dict(name='Use passing answers for the rejected DPO examples',file=downloads+'.tsx',
       edit=('output && !output.pass','output && output.pass'),parent=[downloads+'.test.tsx'],head=[downloads+'.test.tsx']),
  dict(name='Put failed deletions at the end of history',file=history+'.ts',
       edit=('historicalScans.splice(insertIndex, 0, deletedScan);','historicalScans.push(deletedScan);'),parent=[history+'.test.ts'],head=[history+'.test.ts']),
  dict(name='Open the obsolete media bookmark after a newer one',file=media+'.tsx',
       edit=('fetchMediaItemByHash(hashParam).then((result) => {\n        if (cancelled) {','fetchMediaItemByHash(hashParam).then((result) => {\n        if (false) {'),parent=[media+'.test.tsx'],head=[media+'.test.tsx']),
  dict(name='Send all results after the user selects a filter',file=results+'.tsx',
       edit=('setFilterMode(mode);',"setFilterMode('all');"),parent=[results+'.test.tsx'],head=[results+'.browser.tsx'],pattern='routes filter choices'),
]

def perform(rev,label,num,item):
    folder=dest/rev/'faults'
    folder.mkdir(exist_ok=True,parents=True)
    result=folder/(str(num)+'.json')
    log=folder/(str(num)+'.log')
    paths=item[label]
    command=[str(repo/'node_modules/.bin/vitest'),'run',*paths,'--bail=0','--maxWorkers=1','--sequence.shuffle','--sequence.seed=54421','--reporter=default','--reporter=json','--outputFile='+str(result)]
    if any('.browser.' in p for p in paths):command+=['--config','vitest.browser.config.ts','-t',item['pattern']]
    source=app/item['file']
    original=source.read_text()
    before,after=item['edit']
    assert original.count(before)==1,item
    try:
        source.write_text(original.replace(before,after))
        with log.open('w') as f:
            code=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT,cwd=app,timeout=180).returncode
    finally:
        source.write_text(original)
    data=json.loads(result.read_text())
    failures=[t['fullName'] for suite in data['testResults'] for t in suite['assertionResults'] if t['status']=='failed']
    assert bool(failures)==bool(code),(code,len(failures))
    assert data['numPassedTests'] or failures
    if label=='head':
        assert failures, item['name']
    print(label,num,data['numPassedTests'],'passed',len(failures),'failed',flush=True)
    return dict(rev=rev,side=label,spec=item,passed=data['numPassedTests'],failed=failures)

if __name__=='__main__':
    out=[]
    for key,label in [('before','parent'),('after','head')]:
        rev=batch[key]
        subprocess.run(['git','switch','-q','--detach',rev],cwd=repo,check=True)
        for n,p in enumerate(probes):
            out.append(perform(rev,label,n,p))
            (dest/'faults.json').write_text(json.dumps(out,indent=2)+'\n')
