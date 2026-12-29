"""Local same-image matching and linear-axis data verification."""
import argparse,csv,hashlib,json
from pathlib import Path
import cv2 as cv
import numpy as np
from evidence import image

def clone(a):
    cv.setRNGSeed(110)
    h,w=a.shape[:2]
    r=min(1,1200/max(w,h))
    g=cv.cvtColor(a,cv.COLOR_BGR2GRAY)
    if r<1:g=cv.resize(g,None,fx=r,fy=r,interpolation=cv.INTER_AREA)
    kp,d=cv.SIFT_create(nfeatures=3600,contrastThreshold=.018).detectAndCompute(g,None)
    result=dict(status='insufficient',keypoints=len(kp),points=[],size=[w,h])
    if len(kp)<16:return result,a.copy()
    result['status']='no_candidate'
    p=np.float32([k.pt for k in kp])
    nearest={}
    for i,group in enumerate(cv.BFMatcher().knnMatch(d,d,k=8)):
        good=[m for m in group if np.linalg.norm(p[i]-p[m.trainIdx])>=20]
        if len(good)>1 and good[0].distance<.74*good[1].distance:
            nearest[i]=good[0].trainIdx
    links=[(i,j) for i,j in nearest.items() if nearest.get(j)==i]
    marked=a.copy()
    if len(links)<16:return result,marked
    src,dst=p[np.int32(links)].transpose(1,0,2).copy()
    # Fit both directions and verify registered high-frequency texture.
    for _ in range(4):
        if len(src)<8:break
        M,mask=cv.estimateAffinePartial2D(src,dst,method=cv.RANSAC,ransacReprojThreshold=2.5,maxIters=3000)
        if M is None:break
        ok=mask.ravel().astype(bool)
        u,v=src[ok],dst[ok]
        src,dst=src[~ok],dst[~ok]
        if len(u)<8 or not .4<=np.linalg.norm(M[0,:2])<=2.5:continue
        def residual(z):
            z=z.astype(np.float32)
            return z-cv.GaussianBlur(z,(7,7),1.4)
        aligned=residual(cv.warpAffine(g,M,g.shape[::-1]))
        ref=residual(g)
        hits={}
        for i,j in zip(u,v):
            x,y=np.rint(j).astype(int)
            if min(x,y,g.shape[1]-x,g.shape[0]-y)<9:continue
            sl=np.s_[y-8:y+9,x-8:x+9]
            if cv.matchTemplate(aligned[sl],ref[sl],cv.TM_CCORR_NORMED)[0,0]<.65:continue
            left,right=[tuple(np.rint((t+.5)/r-.5).astype(int)) for t in (i,j)]
            hits.setdefault(tuple(sorted((left,right))),(*left,*right))
        if len(hits)<8:continue
        pts=np.int32(list(hits.values()))
        if min(cv.contourArea(cv.convexHull(q.copy())) for q in (pts[:,:2],pts[:,2:]))*r*r<160:continue
        for x,y,X,Y in pts[::max(1,len(pts)//15)]:
            cv.line(marked,(x,y),(X,Y),(0,200,255),1,cv.LINE_AA)
        for q,color in [(pts[:,:2],(40,40,235)),(pts[:,2:],(230,110,5))]:
            cv.polylines(marked,[cv.convexHull(q.copy())],True,color,max(2,w//500))
        result.update(status='candidate',points=pts.tolist())
        break
    return result,marked

def digitize(a,axes,rgb=None):
    x0,x1,y0,y1=axes
    if not np.isfinite(axes).all() or x1<=x0 or y1<=y0:raise ValueError('需递增的有限线性轴范围')
    h,w=a.shape[:2]
    if rgb is None:mask=cv.cvtColor(a,cv.COLOR_BGR2GRAY)<128
    else:
        color=bytes.fromhex(rgb.lstrip('#'))
        if len(color)!=3:raise ValueError('使用 RRGGBB')
        mask=np.max(np.abs(a.astype(np.int16)-list(color[::-1])),axis=2)<=40
    ys=np.full(w,np.nan)
    for i,col in enumerate(mask.T):
        rows=np.flatnonzero(col)
        if len(rows) and np.ptp(rows)<=max(4,h*.12) and (len(rows)==1 or np.diff(rows).max()<=2):
            ys[i]=np.median(rows)
    idx=np.flatnonzero(np.isfinite(ys))
    if len(idx)<w*.85 or np.diff(idx).max()>w*.05:raise ValueError('单线覆盖不足或存在多线，请裁到绘图区并选色')
    return np.linspace(x0,x1,w),y1-ys*(y1-y0)/(h-1)

def curve(a,axes,rgb=None,raw=None,tol=None,second=None):
    x,y=digitize(a,axes,rgb)
    ok=np.isfinite(y)
    pix=(axes[3]-axes[2])/(len(a)-1)
    out=dict(axes=axes,columns=len(x),readable=int(ok.sum()),y_per_pixel=pix)
    columns=dict(x=x,extracted=y)
    view=a.copy()
    def draw(vals,color):
        for i in np.flatnonzero(np.isfinite(vals)):
            row=(axes[3]-vals[i])/pix
            if 0<=row<len(a):cv.circle(view,(int(i),round(row)),1,color,-1)
    draw(y,(0,160,0))
    if second is not None:
        xx,yy=digitize(second,axes,rgb)
        vals=np.interp(x,xx,yy)
        columns['second']=vals
        both=ok & np.isfinite(vals)
        adj=both[:-1]&both[1:]
        def corr(l,r):
            if len(l)<20 or min(l.std(),r.std())<1e-10:return None
            return float(np.corrcoef(l,r)[0,1])
        c=corr(y[both],vals[both])
        dc=corr(np.diff(y)[adj],np.diff(vals)[adj])
        out['shape']=dict(shared=int(both.sum()),r=c,difference_r=dc,
            candidate=None if c is None or dc is None or both.mean()<.8 else c>=.99 and dc>=.85)
        draw(vals,(200,70,0))
    if raw is not None:
        if tol is None or not np.isfinite(tol) or tol<0:raise ValueError('指定非负 y 轴绝对容差 --tol')
        with raw.open(encoding='utf-8-sig',newline='') as f:
            reader=csv.reader(f)
            if next(reader,None)!=['x','y']:raise ValueError('CSV 表头应为 x,y')
            arr=np.array(list(reader),float)
        if arr.ndim!=2 or arr.shape[1]!=2 or len(arr)<2 or not np.isfinite(arr).all() or np.any(np.diff(arr[:,0])<=0):
            raise ValueError('至少两行有限数，x 严格递增')
        ref=np.interp(x,*arr.T,left=np.nan,right=np.nan)
        valid=np.isfinite(ref)&ok
        if valid.sum()<2:raise ValueError('有效重叠不足')
        diff=y-ref
        columns.update(reference=ref,residual=diff)
        k=int(np.nanargmax(abs(diff)))
        out['raw']=dict(rows=len(arr),compared=int(valid.sum()),tolerance=tol,
            outside=int((abs(diff)>tol).sum()),max_error=float(abs(diff[k])),peak_x=float(x[k]),
            rmse=float(np.sqrt(np.mean(diff[valid]**2))),coverage=float(valid.mean()))
        draw(ref,(0,60,230))
    return out,view,columns

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['clone','curve'])
    ap.add_argument('file',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('--axes',nargs=4,type=float)
    ap.add_argument('--rgb')
    ap.add_argument('--raw',type=Path)
    ap.add_argument('--tol',type=float)
    ap.add_argument('--second',type=Path)
    args=ap.parse_args()
    data=args.file.read_bytes()
    a=image(data)
    cols={}
    if args.mode=='clone':
        if any(v is not None for v in [args.axes,args.rgb,args.raw,args.second,args.tol]):ap.error('clone 仅接收图像和输出目录')
        result,view=clone(a)
    else:
        if not args.axes:ap.error('请给出 --axes xmin xmax ymin ymax')
        b=image(args.second.read_bytes()) if args.second else None
        result,view,cols=curve(a,args.axes,args.rgb,args.raw,args.tol,b)
        result['rgb']=args.rgb
    result['sha256']={key:hashlib.sha256(path.read_bytes()).hexdigest() for key,path in [('file',args.file),('raw',args.raw),('second',args.second)] if path}
    dest=args.output
    dest.mkdir(parents=True)
    (dest/'evidence.png').write_bytes(cv.imencode('.png',view)[1].tobytes())
    if cols:
        with (dest/'trace.csv').open('w',encoding='utf8',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(cols)
            for row in zip(*cols.values()):writer.writerow([v if np.isfinite(v) else '' for v in row])
    (dest/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf8')
if __name__=='__main__':main()
