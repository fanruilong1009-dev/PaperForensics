from pathlib import Path
import sys,csv,json,hashlib
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from triage14 import compare,clone12,cv
cv.setNumThreads(1)
def predict(pair):
    p,expected=pair
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:raise ValueError(p)
    try:a=clone12.read(data)
    except ValueError:return dict(sha=expected,state='尺寸限制')
    r=compare(a)
    return dict(sha=expected,**{k:v for k,v in r.items() if k not in ('locations','deferred')})
if __name__=='__main__':
    action,d=sys.argv[1:]
    root=Path(d)
    dest=root/'pred14.json'
    if action=='predict':
        names=(root/'ids').read_text().splitlines()
        sums={n:h for h,n in (s.split() for s in (root/'SHA256SUMS').read_text().splitlines())}
        old=Path(__file__).resolve().parents[1]/'benchmark'
        excluded={r['sha'] for path in ['clone11.json','v12/results12.json'] for r in json.loads((old/path).read_text())['rows'].values()}
        excluded.update(r['sha'] for r in json.loads((old/'v13/eval13.json').read_text())['13']['rows'].values())
        assert len(set(sums[n] for n in names)-excluded)==len(names)
        with ProcessPoolExecutor(5) as pool:
            results={}
            for n,v in zip(names,pool.map(predict,[(root/n,sums[n]) for n in names])):
                results[n]=v
                if len(results)%20==0:print(len(results),flush=True)
        with dest.open('x') as f:json.dump(results,f)
    elif action=='evaluate':
        labels={r['case_id']:r['annotation']!='authentic' for r in csv.DictReader((root/'train.csv').open())}
        rows=json.loads(dest.read_text())
        for n,r in rows.items():r['positive']=labels[Path(n).stem]
        (root/'eval14.json').write_text(json.dumps(dict(prediction_sha=hashlib.sha256(dest.read_bytes()).hexdigest(),rows=rows),indent=2))
