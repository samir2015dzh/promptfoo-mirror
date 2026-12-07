import subprocess,os,sys
from pathlib import Path
refs={'12970': '8c473d8357e165ac72d4702cd077921438791b61', '12911': 'a5f8b25ba99bf1900fcc755e74908032924bbd46', '12915': '114ba1565e97595578dccfb5daf54498f264b781', '12977': '9702484ad1a72c7604153af1f08f4e21ca5dea87', '12935': '912b646a951d1c7e27e5f553ee6fb7198abfc31b', 'main': '67bafc486aaaf4d4aadacd0e036a1d3e598163c7', 'combined': '8bdd467c9d5b5ecbb13debe64ce29205fd630e50'}
def git(*args):return subprocess.check_output(['git',*args],text=True).strip()
notes=[]
def note(message):
    print(message,flush=True)
    notes.append(message)
def squash(target,pr,base):
    tree=git('merge-tree','--write-tree','--merge-base='+base,target,pr)
    note('Squash '+pr+' into '+target+' against '+base+' produced '+tree+'.')
    return git('-c','user.name=Replay','-c','user.email=replay@example.invalid','commit-tree',tree,'-p',target,'-m','Local replay')
for name,pin in refs.items():note(name+' is '+pin+'.')
base=squash(refs['main'],refs['12970'],refs['main'])
request=squash(refs['12915'],refs['12977'],refs['12915'])
request=squash(request,refs['12935'],refs['12915'])
focused=squash(base,request,refs['12970'])
def suites(a,b):
    changed=git('diff','--diff-filter=AMR','--name-only',refs[a],refs[b]).splitlines()
    return set(f for f in changed if f.startswith('test/') and f.endswith('.test.ts'))
alone=suites('12911','12915')
family=alone | suites('12915','12977') | suites('12915','12935')
inputs=[]
for label,tip,planned in [('Original PR',refs['12915'],alone),('Integrated provider PRs',focused,family),('Combined',refs['combined'],family)]:
    exists=set(git('ls-tree','-r','--name-only',tip,'test').splitlines())
    keep=sorted(planned & exists)
    note(label+' has '+str(len(keep))+' modified suites on tree '+git('rev-parse',tip+'^{tree}')+'.')
    if planned-exists:note('Consolidated paths '+', '.join(sorted(planned-exists)))
    inputs.append((tip,keep))
with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:print('\n\n'.join(notes),file=f)
import json
Path(os.environ['RUNNER_TEMP'],'provider.json').write_text(json.dumps(inputs))
