"""V12. Keep V11 results, inspect unmatched images at additional scales."""
import json,hashlib,sys
from pathlib import Path
from functools import lru_cache
import cv2 as cv
import numpy as np
from inspect11 import clone
from PIL import Image
import io

def read(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.width*im.height>16000000 or min(im.size)<32:raise ValueError('32 px minimum side, 16 MP maximum')
        return cv.cvtColor(np.asarray(im.convert('RGB')),cv.COLOR_RGB2BGR)

def features(a,b):
    # Compare aligned square neighborhoods, including four quadrants.
    def norm(x,y):
        return float((x*y).sum()/max(1e-6,np.sqrt((x*x).sum()*(y*y).sum())))
    u=a-cv.GaussianBlur(a,(0,0),1.45)
    v=b-cv.GaussianBlur(b,(0,0),1.45)
    n=len(a)//2
    tiles=sorted(norm(u[i:i+n,j:j+n],v[i:i+n,j:j+n]) for i in (0,n) for j in (0,n))
    return [norm(a-a.mean(),b-b.mean()),norm(u,v),*tiles,
            norm(np.diff(a,axis=0),np.diff(b,axis=0)),norm(np.diff(a),np.diff(b))]

@lru_cache(None)
def load():
    return [(np.array(w),np.array(b)) for w,b in json.loads(Path(__file__).with_name('patch12.json').read_text())]

def network(f):
    z=np.array(f)
    for w,b in load()[:-1]:z=np.maximum(0,z@w+b)
    w,b=load()[-1]
    return float((z@w+b)[0])

def proposals(g,mirror):
    h,w=g.shape
    sift=cv.SIFT_create(nfeatures=1650,contrastThreshold=.003,edgeThreshold=18)
    # Local contrast normalization keeps weak textures in the proposal pool.
    if not mirror:
        f=g.astype(np.float32)
        m=cv.blur(f,(15,15))
        std=np.sqrt(np.maximum(cv.blur(f*f,(15,15))-m*m,1))
        g=np.uint8(np.clip(125+32*(f-m)/std,0,255))
    kp,d=sift.detectAndCompute(g,None)
    if len(kp)<3:return []
    other,e=sift.detectAndCompute(cv.flip(g,1),None) if mirror else (kp,d)
    if e is None:return []
    pairs={}
    for i,group in enumerate(cv.BFMatcher().knnMatch(d,e,k=min(6,len(e)))):
        x,y=kp[i].pt
        for m in group:
            q=other[m.trainIdx]
            xx,yy=q.pt
            X=w-1-xx if mirror else xx
            if (X-x)**2+(yy-y)**2<14**2:continue
            if m.distance>320:break
            key=tuple(round(k) for k in [x,y,xx,yy])
            if (x,y)<(X,yy) or mirror:
                pairs[key]=min(m.distance,pairs.get(key,999))
            break
    return sorted(pairs,key=pairs.get)[:100]

def local(g,mirror):
    h,w=g.shape
    a=g.astype(np.float32)
    b=cv.flip(a,1) if mirror else a
    best=None
    for x,y,X,Y in proposals(g,mirror):
        for r in (16,10,7):
            if min(x,y,X,Y,w-x,w-X,h-y,h-Y)<r:continue
            u=a[y-r:y+r,x-r:x+r]
            if u.std()<1.25:continue
            l,t=max(0,X-r-4),max(0,Y-r-4)
            _,cc,_,(dx,dy)=cv.minMaxLoc(cv.matchTemplate(b[t:Y+r+4,l:X+r+4],u,cv.TM_CCOEFF_NORMED))
            if cc<.93:continue
            i,j=l+dx+r,t+dy+r
            if max(abs((w-i if mirror else i)-x),abs(j-y))<2*r:continue
            v=b[j-r:j+r,i-r:i+r]
            f=features(u,v)
            if f[1]<.78 or f[3]<.55 or min(f[-2:])<.55:continue
            if f[0]<.987 or f[1]<.945:continue
            if mirror and (f[0]<.998 or f[1]<.99):continue
            if f[0]<.994 and np.bincount(u.astype('uint8').ravel()).max()>.10*u.size:continue
            if f[0]<.999 and f[1]<.96 and r==7:continue
            score=network(f)
            if score<1 or (r==7 and (f[1]<.94 or f[0]<.98)):continue
            rank=f[1]+r*.008
            if best is None or rank>best[0]:
                pts=[[x+s,y+k,w-1-i-s if mirror else i+s,j+k] for s in (-r+1,-r//3,r//3,r-1) for k in (-r+1,-r//3,r//3,r-1)]
                best=(rank,pts,dict(radius=r,mirror=mirror,ncc=f[0],residual=f[1],model_margin=score))
            break
    return best

def detect(a):
    result,marked=clone(a)
    result['method']='V11' if result['points'] else None
    if result['points']:return result,marked
    h,w=a.shape[:2]
    g=a[:,:,np.argmax(cv.meanStdDev(a)[1])]
    for edge in (1600,800):
        scale=min(1,edge/max(h,w))
        layer=g if scale==1 else cv.resize(g,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA)
        for mirror in (False,True):
            z=local(layer,mirror)
            if z is None:continue
            _,pts,stats=z
            ratios=np.array([w/layer.shape[1],h/layer.shape[0]]*2)
            p=np.rint((np.array(pts)+.5)*ratios-.5).astype(np.int32)
            result.update(status='candidate',points=p.tolist(),method='local',working_size=list(layer.shape[::-1]),**stats)
            for k,col in [(0,(0,0,255)),(2,(255,90,0))]:
                cv.polylines(marked,[cv.convexHull(p[:,k:k+2].copy())],True,col,max(1,w//650))
            for x,y,u,v in p[::5]:cv.line(marked,(x,y),(u,v),(0,190,255),1)
            return result,marked
        if max(h,w)<=800:break
    return result,marked

if __name__=='__main__':
    cv.setNumThreads(1)
    _,name,out=sys.argv
    data=Path(name).read_bytes()
    result,marked=detect(read(data))
    result['sha256']=hashlib.sha256(data).hexdigest()
    folder=Path(out)
    folder.mkdir(parents=True)
    (folder/'result.json').write_text(json.dumps(result,indent=2))
    (folder/'evidence.png').write_bytes(cv.imencode('.png',marked)[1].tobytes())
