"""Run predictions before opening labels. See GUIDE.md for the sample."""
from pathlib import Path
import json,csv,sys,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from inspect11 import clone,image,cv,np
cv.setNumThreads(1)
def sha(data):return hashlib.sha256(data).hexdigest()
def score(root):
    sums={n:h for h,n in (s.split() for s in (root/'SHA256SUMS').read_text().splitlines())}
    result={}
    for n in (root/'ids').read_text().splitlines():
        p=root/n
        if not p.exists():
            result[n]=dict(status='missing')
            continue
        data=p.read_bytes()
        if sha(data)!=sums[n]:raise ValueError(n)
        try:
            r,_=clone(image(data))
            result[n]=r
        except ValueError:result[n]=dict(status='unsupported')
        result[n]['sha']=sha(data)
    return result

def evaluate(root,results):
    with (root/'train.csv').open(newline='') as f:
        labels={row['case_id']:row for row in csv.DictReader(f)}
    counts=dict(tp=0,fp=0,tn=0,fn=0,skip_positive=0,skip_negative=0)
    localized=0
    for n,r in results.items():
        label=labels[Path(n).stem]
        pos=label['annotation']!='authentic'
        r['positive']=pos
        if r['status'] not in ['candidate','no_candidate']:
            counts['skip_positive' if pos else 'skip_negative']+=1
            continue
        hit=r['status']=='candidate'
        counts[('tp' if pos else 'fp') if hit else ('fn' if pos else 'tn')]+=1
        if hit and pos:
            h,w=json.loads(label['shape'])
            assert [w,h]==r['size']
            pts=np.array(r['points'])
            best=0
            for inst in label['annotation'].split(';'):
                mask=np.zeros(h*w,bool)
                for start,length in np.array(json.loads(inst)).reshape(-1,2):
                    mask[start-1:start-1+length]=True
                both=mask[pts[:,0]*h+pts[:,1]] & mask[pts[:,2]*h+pts[:,3]]
                best=max(best,int(both.sum()))
            r['paired_in_one_mask']=best
            localized+=int(best>=4)
    def ratio(a,b):return round(a/b,5) if b else None
    t,f,n,m,p,q=counts.values()
    return dict(counts=counts,coverage=ratio(t+f+n+m,len(results)),recall_scored=ratio(t,t+m),
        recall_including_skips=ratio(t,t+m+p),false_alert_rate_scored=ratio(f,f+n),
        precision=ratio(t,t+f),at_least_four_pairs_inside_one_instance=localized,rows=results)
if __name__=='__main__':
    mode,folder=sys.argv[1:]
    root=Path(folder)
    if mode=='predict':
        with (root/'pred.json').open('x') as f:json.dump(score(root),f)
    elif mode=='evaluate':
        obj=evaluate(root,json.loads((root/'pred.json').read_text()))
        obj['prediction_sha256']=sha((root/'pred.json').read_bytes())
        obj['detector_sha256']=sha((Path(__file__).resolve().parents[1]/'scripts/inspect11.py').read_bytes())
        (root/'eval.json').write_text(json.dumps(obj,indent=2))
        print({k:v for k,v in obj.items() if k!='rows'})
