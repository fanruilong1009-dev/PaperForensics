import sys,re,json,hashlib
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'scripts'))
from desk import pdf,pattern
anchors=json.loads((here/'anchors8.json').read_text())
result=[]
for paper,val in anchors.items():
    data=(Path(sys.argv[1])/(paper+'.pdf')).read_bytes()
    matches=[]
    rows=[r for r in pdf(data) if 'p≈' in r[2]]
    for p,src,msg in rows:
        m=pattern.fullmatch(src)
        if m and m.groups()[:3]==('F','1','23') and float(m.group(4))==float(val):matches.append([p,src])
    result.append(dict(doi='10.1371/journal.pone.'+paper,sha256=hashlib.sha256(data).hexdigest(),target=val,found=matches,count=len(rows)))
    print(paper,val,len(rows),matches)
Path(sys.argv[2]).write_text(json.dumps(result,indent=2))
