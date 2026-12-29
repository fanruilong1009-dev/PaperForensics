"""Fit using development data only. Never pass the evaluation directory."""
import sys,json,csv
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from clone13 import *
cv.setNumThreads(1)
def sample(pair):
    path,row=pair
    a=read(path.read_bytes())
    h,w=a.shape[:2]
    masks=[]
    if row['annotation']!='authentic':
        for seg in row['annotation'].split(';'):
            mask=np.zeros(h*w,bool)
            for s,l in np.array(json.loads(seg)).reshape(-1,2):mask[s-1:s-1+l]=True
            masks.append(mask.reshape(w,h).T)
    vals=[]
    for q in candidates(a):
        W,H=q['shape']
        x,y,i,j=q['x'],q['y'],q['i'],q['j']
        if q['mirror']:i=W-1-i
        hit=any(m[int(h*y/H),int(w*x/W)] and m[int(h*j/H),int(w*i/W)] for m in masks)
        vals.append([q['f'],int(hit),path.stem])
    return vals
def fit(rows):
    from sklearn.ensemble import ExtraTreesClassifier
    x,y,groups=zip(*rows)
    clf=ExtraTreesClassifier(n_estimators=48,max_depth=6,min_samples_leaf=3,random_state=13,class_weight='balanced').fit(x,y)
    def pack(t,i):
        if t.children_left[i]<0:return round(float(t.value[i,0,1]/t.value[i].sum()),7)
        return [int(t.feature[i]),round(float(t.threshold[i]),9),pack(t,t.children_left[i]),pack(t,t.children_right[i])]
    return dict(n=len(rows),positive=sum(y),images=len(set(groups)),trees=[pack(m.tree_,0) for m in clf.estimators_])
if __name__=='__main__':
    cache=Path(sys.argv[1])
    if not cache.exists():
        tasks=[]
        for directory in sys.argv[3:]:
            root=Path(directory)
            labels={r['case_id']:r for r in csv.DictReader((root/'train.csv').open())}
            tasks.extend((root/n,labels[Path(n).stem]) for n in (root/'ids').read_text().splitlines())
        with ProcessPoolExecutor(5) as pool:cache.write_text(json.dumps([v for group in pool.map(sample,tasks) for v in group]))
    obj=fit(json.loads(cache.read_text()))
    Path(sys.argv[2]).write_text(json.dumps(obj))
    print({k:v for k,v in obj.items() if k!='trees'})
