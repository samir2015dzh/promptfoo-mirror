from pathlib import Path
import subprocess,json,os,sys,re,textwrap

folder=Path(__file__).resolve().parent
number=sys.argv[1]
dest=folder/('pr-'+number)
meta=json.loads((dest/'spec.json').read_text())
metrics=('Lines','Statements','Branches','Functions')
from positions import hits

def fetch(rev,project):
    files=dest/rev/project
    path=files/'v8/coverage-final.json'
    if not files.exists():return {},0
    info=json.loads(path.read_text())
    subset={name.split('/src/app/')[1]:v for name,v in info.items() if '/src/app/' in name}
    if project=='jsdom':assert set(subset)==set(meta['product']),set(subset)^set(meta['product'])
    tests=json.loads((files/'cases.json').read_text())
    assert tests['success']
    return hits(subset),tests['numPassedTests']

def combine(rev):
    unit,n=fetch(rev,'jsdom')
    chromium,c=fetch(rev,'chromium')
    for m in chromium:
        for pos in unit[m]:
            if chromium[m].get(pos,False):
                unit[m][pos]=True
    return unit,dict(jsdom=n,chromium=c)

def analysis(paths,old,new):
    result={}
    for m in metrics:
        source={i for i in old[m] if i[0] in paths}
        candidate={i for i in new[m] if i[0] in paths}
        stable=source&candidate
        a={i for i in stable if old[m][i]}
        b={i for i in stable if new[m][i]}
        row=dict(before=len(a),after=len(b),total=len(stable),gained=list(b-a),lost=list(a-b),unmatched=len(source^candidate))
        result[m]=row
    return result

old,n0=combine(meta['before'])
new,n1=combine(meta['after'])
print(n0,n1)
product=meta['product']
total=analysis(product,old,new)
for m,row in total.items():
    print(m,row['before'],row['after'],row['total'],len(row['lost']),'lost',row['unmatched'],'mismatched')
byFile={p:analysis([p],old,new) for p in product}
for p,ms in byFile.items():
    lines=ms['Lines']
    if lines['lost']:
        print(p,len(lines['lost']),'lines lost')
(dest/'summary.json').write_text(json.dumps(dict(
    refs=[meta['before'],meta['after']],cases=[n0,n1],total=total,byFile=byFile),indent=2)+'\n')
