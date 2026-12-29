"""Fixed detector, synthetic holdout. The scorer alone sees labels."""
from pathlib import Path
import csv,sys,subprocess,json,hashlib
import numpy as np
import cv2 as cv
base=Path(__file__).resolve().parents[1]/'scripts'
def digest():
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [base/'audit.py',base/'patches.py']}
def prepare(dest,seed):
    root=Path(dest)
    root.mkdir()
    data=root/'inputs'
    data.mkdir()
    rng=np.random.default_rng(int(seed))
    def field(strip):
        a=rng.normal(121,32,(64,270) if strip else (192,192)).clip(0,255).astype('uint8')
        for i in range(6 if strip else 140):
            center=(22+43*i,32+int(rng.integers(-3,4))) if strip else tuple(rng.integers(0,192,2))
            cv.ellipse(a,center,(15,5) if strip else tuple(rng.integers(2,10,2)),0,0,360,int(rng.integers(5,50 if strip else 250)),-1)
        return cv.GaussianBlur(a,(7,7),1.4)
    labels={}
    with (data/'pairs.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['id','kind','value','df','df2','op','p'])
        for i,k in enumerate(rng.permutation(48)):
            kind=int(k)%8
            strip=kind in [3,7]
            a,b=field(strip),field(strip)
            if kind==0: b=cv.resize(a[30:170,25:165],(180,180))
            if kind==1: b[80:144,80:144]=cv.rotate(a[10:74,10:74],cv.ROTATE_180)
            if kind==2:
                if int(seed)==472903: x,y,u,v=20,20,65,65
                else: x,y,u,v=rng.integers(0,161,4)
                b[v:v+32,u:u+32]=a[y:y+32,x:x+32]
            if kind==3: b=cv.resize(a,(216,51))
            if kind==5: b=cv.GaussianBlur(b,(5,5),1.2)
            if kind==6:
                for m in (a,b): cv.putText(m,'100 um',(8,180),0,.65,255,2)
            names=[f'{i}-{j}.jpg' for j in range(2)]
            for name,m in zip(names,(a,b)):
                assert cv.imwrite(str(data/name),m,[cv.IMWRITE_JPEG_QUALITY,88])
            w.writerow([i,'image',*names,'','',''])
            labels[str(i)]=kind
    (root/'answers.json').write_text(json.dumps(dict(seed=seed,hashes=digest(),labels=labels)))
def predict(dest):
    root=Path(dest)
    subprocess.run([sys.executable,str(base/'audit.py'),str(root/'inputs/pairs.csv'),str(root/'pred')],check=True)
def score(dest):
    root=Path(dest)
    truth=json.loads((root/'answers.json').read_text())
    if digest()!=truth['hashes']: raise ValueError('detector changed')
    rows=json.loads((root/'pred.json').read_text())
    if len(rows)!=48 or {r['id'] for r in rows}!=set(truth['labels']): raise ValueError('coverage')
    counts=[0]*8
    for r in rows:
        if r['status'] not in ('待核','未达阈值'): raise ValueError(r['status'])
        counts[truth['labels'][r['id']]]+=int(r['status']=='待核')
    tp,fp=sum(counts[:4]),sum(counts[4:])
    out=dict(seed=truth['seed'],hashes=digest(),hits=counts,TP=tp,FN=24-tp,TN=24-fp,FP=fp,recall=tp/24,false_positive_rate=fp/24,miss_rate=1-tp/24)
    (root/'scores.json').write_text(json.dumps(out,indent=2))
    print(out)
if __name__=='__main__': {'prepare':prepare,'predict':predict,'score':score}[sys.argv[1]](*sys.argv[2:])
