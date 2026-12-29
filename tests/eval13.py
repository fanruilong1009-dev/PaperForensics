import csv,sys,json,hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from clone13 import detect,read,cv,np
cv.setNumThreads(1)
def sha(data):return hashlib.sha256(data).hexdigest()
def predict(args):
    path,expected,folder=args
    data=path.read_bytes()
    assert sha(data)==expected
    try:a=read(data)
    except ValueError:return dict(status='unsupported',sha=expected)
    res,mask=detect(a)
    res['sha']=expected
    if mask.any():
        encoded=cv.imencode('.png',mask)[1].tobytes()
        (folder/path.name).write_bytes(encoded)
        res['mask_sha']=sha(encoded)
    return res
def assess(root):
    labels={r['case_id']:r for r in csv.DictReader((root/'train.csv').open())}
    out={}
    for v in ('12','13'):
        pred=root/('v'+v+'.json')
        rows=json.loads(pred.read_text())
        counts=dict(tp=0,fp=0,tn=0,fn=0,skip_pos=0,skip_neg=0)
        for n,r in rows.items():
            row=labels[Path(n).stem]
            pos=row['annotation']!='authentic'
            hit=r['status']=='candidate'
            r['positive']=pos
            if r['status'] not in ('candidate','no_candidate'):
                counts['skip_pos' if pos else 'skip_neg']+=1
                continue
            counts[('tp' if pos else 'fp') if hit else ('fn' if pos else 'tn')]+=1
            if v=='13' and pos:
                r['iou']=0.
                if hit:
                    data=(root/'masks'/Path(n).name).read_bytes()
                    assert sha(data)==r['mask_sha']
                    mask=cv.imdecode(np.frombuffer(data,np.uint8),0)>0
                    h,w=json.loads(row['shape'])
                    actual=np.zeros(h*w,bool)
                    for part in row['annotation'].split(';'):
                        for start,length in np.array(json.loads(part)).reshape(-1,2):
                            actual[start-1:start-1+length]=True
                    actual=actual.reshape(w,h).T
                    r['iou']=round(float((actual&mask).sum()/(actual|mask).sum()),6)
        print(v,counts)
        out[v]=dict(counts=counts,prediction_sha=sha(pred.read_bytes()),rows=rows)
    (root/'eval13.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':
    mode,arg=sys.argv[1:]
    root=Path(arg)
    if mode=='predict':
        names=(root/'ids').read_text().splitlines()
        sums={n:h for h,n in (s.split() for s in (root/'SHA256SUMS').read_text().splitlines())}
        folder=root/'masks'
        folder.mkdir()
        with ProcessPoolExecutor(5) as pool:
            rows={}
            for k,(n,r) in enumerate(zip(names,pool.map(predict,[(root/n,sums[n],folder) for n in names]))):
                rows[n]=r
                if (k+1)%30==0:print(k+1,flush=True)
        with (root/'v13.json').open('x') as f:json.dump(rows,f)
    elif mode=='evaluate':assess(root)
