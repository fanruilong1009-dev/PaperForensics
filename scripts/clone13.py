"""Multi-region review, with a classifier for registered scientific image patches."""
import json,hashlib,sys
from pathlib import Path
from functools import lru_cache
import cv2 as cv
import numpy as np
from clone12 import proposals,features,read
from inspect11 import clone

def describe(a,b,x,y,u,v,w,h):
    f=features(a,b)
    hpf=a-cv.GaussianBlur(a,(0,0),1.4)
    dx,dy=np.diff(a,axis=1),np.diff(a,axis=0)
    e=dx.std()+dy.std()+1e-5
    return f+[float(hpf.std()),float(a.std()),float(min(dx.std(),dy.std())/e),
        float(np.bincount(a.astype('uint8').ravel()).max()/a.size),
        float(min(x,y,u,v,w-x,w-u,h-y,h-v)/min(w,h)),float(len(a)/min(w,h)),
        float(np.mean(abs(a-b))),float((abs(hpf)>1).mean())]

def collect(g,mirror):
    h,w=g.shape
    a=g.astype('f')
    b=cv.flip(a,1) if mirror else a
    shifts={}
    for x,y,X,Y in proposals(g,mirror):
        for r in (16,10,7):
            if min(x,y,X,Y,w-x,w-X,h-y,h-Y)<r:continue
            u=a[y-r:y+r,x-r:x+r]
            if u.std()<1.15:continue
            l,t=max(0,X-r-4),max(0,Y-r-4)
            _,cc,_,(dx,dy)=cv.minMaxLoc(cv.matchTemplate(b[t:Y+r+4,l:X+r+4],u,cv.TM_CCOEFF_NORMED))
            if cc<.90:continue
            i,j=l+dx+r,t+dy+r
            xx=w-1-i if mirror else i
            if max(abs(xx-x),abs(j-y))<2*r:continue
            v=b[j-r:j+r,i-r:i+r]
            f=describe(u,v,x,y,xx,j,w,h)
            if f[1]<.60 or f[3]<.32:continue
            key=(i-x,j-y)
            rank=f[1]+.004*r+.2*f[0]
            if key not in shifts or shifts[key][0]<rank:
                shifts[key]=(rank,dict(x=x,y=y,i=i,j=j,r=r,mirror=mirror,f=f,shape=[w,h]))
    return [r for _,r in sorted(shifts.values(),key=lambda p:-p[0])[:12]]

def layers(a):
    h,w=a.shape[:2]
    g=a[:,:,np.argmax(cv.meanStdDev(a)[1])]
    for edge in (1600,800):
        ratio=min(1,edge/max(h,w))
        yield g if ratio==1 else cv.resize(g,None,fx=ratio,fy=ratio,interpolation=cv.INTER_AREA)
        if edge>=max(h,w) and max(h,w)<=800:break

def candidates(a):
    return [r for layer in layers(a) for m in (False,True) for r in collect(layer,m)]

@lru_cache(None)
def trees():
    return json.loads(Path(__file__).with_name('forest13.json').read_text())['trees']

def vote(f):
    def leaf(node):
        while isinstance(node,list):
            node=node[2 if f[node[0]]<=node[1] else 3]
        return node
    return sum(map(leaf,trees()))/len(trees())

def aligned_mask(g,M,seeds):
    """Region growing on locally correlated texture in destination coordinates."""
    h,w=g.shape
    src=cv.warpAffine(g,M,(w,h)).astype('f')
    dst=g.astype('f')
    def residual(a):return a-cv.GaussianBlur(a,(0,0),1.5)
    u,v=residual(src),residual(dst)
    def mean(a):return cv.blur(a,(9,9))
    energy=np.sqrt(np.maximum(0,mean(u*u)*mean(v*v)))
    good=((mean(u*v)>.69*energy)&(energy>.32)&(mean(abs(src-dst))<30)).astype('uint8')
    joined=cv.morphologyEx(good,cv.MORPH_CLOSE,np.ones((5,5),np.uint8))
    count,labels,stats,_=cv.connectedComponentsWithStats(joined)
    select=np.zeros(count,np.uint8)
    for x,y in seeds:
        select[labels[max(0,y-3):y+4,max(0,x-3):x+4]]=1
    select[0]=0
    select[stats[:,4]<24]=0
    end=select[labels]
    start=cv.warpAffine(end,cv.invertAffineTransform(M),(w,h),flags=cv.INTER_NEAREST)
    return start|end

def detect(a):
    cv.setRNGSeed(13)
    h,w=a.shape[:2]
    base,_=clone(a)
    hits=[];deferred=[];masks=[]
    def add(mask,meta):
        if not mask.any():
            deferred.append(dict(meta,reason='weak_registration'))
            return
        if mask.shape!=(h,w):mask=cv.resize(mask,(w,h),interpolation=cv.INTER_NEAREST)
        area=int(mask.sum())
        for prev in masks:
            if (prev&mask).sum()>.45*min(area,int(prev.sum())):return
        hits.append(dict(meta,pixels=area))
        masks.append(mask)
    if base['points']:
        pts=np.float32(base['points'])
        x,y,bw,bh=cv.boundingRect(pts[:,:2].copy())
        sat=cv.cvtColor(a[y:y+bh,x:x+bw],cv.COLOR_BGR2HSV)[:,:,1].mean()
        meta=dict(method='keypoints',pairs=len(pts),box=[x,y,bw,bh])
        if len(pts)<25 and (max(bw/bh,bh/bw)>6 or (sat>150 and max(bw/bh,bh/bw)>1.5)):
            deferred.append(dict(meta,reason='strip_or_label'))
        else:
            sc=min(1,1400/max(w,h))
            g=cv.resize(cv.cvtColor(a,cv.COLOR_BGR2GRAY),None,fx=sc,fy=sc,interpolation=cv.INTER_AREA)
            q=pts*sc
            M,_=cv.estimateAffinePartial2D(q[:,:2].copy(),q[:,2:].copy())
            if M is not None:add(aligned_mask(g,M,np.rint(q[:,2:]).astype(int)),meta)
    for layer in layers(a):
        H,W=layer.shape
        possible=[]
        for mirror in (False,True):
            for q in collect(layer,mirror):
                f=q['f']
                score=vote(f)
                x,y,i,j,r=q['x'],q['y'],q['i'],q['j'],q['r']
                meta=dict(method='window',vote=round(score,4),mirror=mirror,
                     working_size=[W,H],centers=[[x,y],[W-1-i if mirror else i,j]],radius=r)
                if not ((score>=.76 and f[0]>.965 and f[1]>.845) or
                        (f[0]>.9997 and f[1]>.998 and f[11]<.55)):
                    if f[0]>.99 and f[1]>.94:deferred.append(dict(meta,reason='background_check'))
                    continue
                M=np.float32([[-1 if mirror else 1,0,W-1-i+x if mirror else i-x],[0,1,j-y]])
                possible.append((score,M,meta))
        for _,M,meta in sorted(possible,key=lambda z:-z[0])[:5]:
            if len(hits)>=6:break
            add(aligned_mask(layer,M,[meta['centers'][1]]),meta)
    mask=np.zeros((h,w),np.uint8)
    for m in masks:mask|=m
    result=dict(status='candidate' if hits else base['status'] if base['status']=='insufficient' else 'no_candidate',
                size=[w,h],regions=hits,secondary=deferred)
    return result,mask*255

def export(a,folder):
    result,mask=detect(a)
    folder.mkdir(parents=True)
    out=a.copy()
    out[mask>0]=out[mask>0]*.52+np.array([25,110,240])*.48
    cv.drawContours(out,cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0],-1,(20,30,240),1)
    for name,pic in [('mask',mask),('overlay',out)]:
        (folder/(name+'.png')).write_bytes(cv.imencode('.png',pic)[1].tobytes())
    result['pixel_sha256']=hashlib.sha256(a.tobytes()).hexdigest()
    (folder/'result.json').write_text(json.dumps(result,indent=2))
    return result

if __name__=='__main__':
    cv.setNumThreads(1)
    _,name,out=sys.argv
    export(read(Path(name).read_bytes()),Path(out))
