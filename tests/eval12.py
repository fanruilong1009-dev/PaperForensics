"""Separated prediction and label scoring. The input root contains ids, train/, SHA256SUMS and train.csv."""
from eval11 import evaluate,sha,Path,sys,json,cv,clone,image
from clone12 import read,detect
from concurrent.futures import ProcessPoolExecutor
def predict(arg):
    path,expected,version=arg
    data=path.read_bytes()
    if sha(data)!=expected:raise ValueError(str(path))
    try:a=(read if version=='12' else image)(data)
    except ValueError:return dict(status='unsupported',sha=expected)
    r,_=(detect if version=='12' else clone)(a)
    r['sha']=expected
    return r

if __name__=='__main__':
    mode,folder,version=sys.argv[1:]
    assert version in ('11','12')
    root=Path(folder)
    path=root/('v'+version+'.json')
    if mode=='predict':
        names=(root/'ids').read_text().splitlines()
        sums={n:h for h,n in (s.split() for s in (root/'SHA256SUMS').read_text().splitlines())}
        assert len(set(sums[n] for n in names))==len(names)
        with ProcessPoolExecutor(4) as pool:
            rows=dict(zip(names,pool.map(predict,[(root/n,sums[n],version) for n in names])))
        with path.open('x') as f:json.dump(rows,f)
        print(sha(path.read_bytes()))
    elif mode=='evaluate':
        obj=evaluate(root,json.loads(path.read_text()))
        obj['prediction_sha256']=sha(path.read_bytes())
        (root/('results'+version+'.json')).write_text(json.dumps(obj,indent=2))
        print({k:v for k,v in obj.items() if k!='rows'})
