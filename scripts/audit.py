import sys, csv, html, base64, math, json
from pathlib import Path
from fractions import Fraction
from decimal import Decimal
from scipy import stats

def number(x):
    v=Decimal(x)
    if not v.is_finite() or abs(v.adjusted())>100 or abs(v.as_tuple().exponent)>100:
        raise ValueError('range')
    return Fraction(v),Fraction(10)**v.as_tuple().exponent/2

def test(kind,value,df='',df2='',op='',p=''):
    x,h=number(value)
    def positive(v):
        a=float(v)
        if not (0<a and math.isfinite(a)): raise ValueError('df')
        return a
    if kind=='GRIM':
        n=int(df)
        if n<1: raise ValueError('n')
        a,b=math.ceil(n*(x-h)),math.floor(n*(x+h))
        return ('相容' if a<=b else '冲突'),(f"可取整数总和 {a} 至 {b}" if a<=b else "舍入区间内无可行整数总和")
    y,j=number(p)
    if not 0<=y<=1: raise ValueError('p')
    if kind in ('t','z','r'):
        x=abs(x)
        if kind=='r':
            if x>1: raise ValueError('r')
            d=positive(df)
            dist=stats.beta(d/2,d/2,loc=-1,scale=2)
        else: dist=stats.norm if kind=='z' else stats.t(positive(df))
        factor=2
    elif kind in ('F','chi2') and x>=0:
        dist=stats.f(positive(df),positive(df2)) if kind=='F' else stats.chi2(positive(df))
        factor=1
    else: raise ValueError('test')
    def prob(v): return factor*dist.sf(float(v))
    lo,mid,hi=prob(x+h),prob(x),prob(max(0,x-h))
    if not 0<=lo<=mid<=hi<=1: raise ValueError('precision')
    if lo==0 and kind!='r': raise ValueError('underflow')
    ok={'=':lo<=float(y+j)+1e-14 and hi>=float(y-j)-1e-14,
        '<':lo<float(y),'>':hi>float(y),'≤':lo<=float(y),'≥':hi>=float(y)}[op]
    return ('相容' if ok else '冲突'),f'p≈{mid:.7g}，考虑舍入 [{lo:.7g}, {hi:.7g}]'

def compare(a,b,enhanced=False):
    import cv2 as c,numpy as np
    c.setRNGSeed(42)
    sift=c.SIFT_create(nfeatures=3500,contrastThreshold=.015)
    def features(im):
        return sift.detectAndCompute(c.cvtColor(im,c.COLOR_BGR2GRAY),None)
    ka,da=features(a)
    best=[]
    for flip in (False,True):
        kb,db=features(c.flip(b,1) if flip else b)
        if da is None or db is None or min(len(da),len(db))<2: continue
        good={}
        for m,n in c.BFMatcher().knnMatch(da,db,k=2):
            if m.distance<.75*n.distance: good[m.trainIdx]=m
        pairs=[(ka[m.queryIdx].pt,kb[m.trainIdx].pt) for m in good.values()]
        if len(pairs)<6: continue
        u,v=np.float32(pairs).transpose(1,0,2).copy()
        M,mask=c.estimateAffinePartial2D(u,v,method=c.RANSAC,ransacReprojThreshold=3)
        if M is None: continue
        idx=mask.ravel()>0
        if idx.mean()<.3:
            if not enhanced or idx.sum()<12:continue
            # Require agreement in local high-frequency content for sparse transforms.
            warped=c.warpAffine(a,M,(b.shape[1],b.shape[0]))
            target=c.flip(b,1) if flip else b
            def residual(im):
                g=c.cvtColor(im,c.COLOR_BGR2GRAY).astype(np.float32)
                return g-c.GaussianBlur(g,(7,7),1.5)
            left,right=map(residual,(warped,target))
            ok=0
            for x,y in set(map(tuple,np.rint(v[idx]).astype(int))):
                if min(x,y,b.shape[1]-x,b.shape[0]-y)<9:continue
                region=np.s_[y-8:y+9,x-8:x+9]
                if c.matchTemplate(left[region],right[region],c.TM_CCORR_NORMED)[0,0]>.72:ok+=1
            if ok<8:continue
        if flip: v[:,0]=b.shape[1]-1-v[:,0]
        if min(c.contourArea(c.convexHull(t[idx])) for t in (u,v))<100: continue
        pts=list(dict.fromkeys(tuple(map(round,(*i,*j))) for i,j in zip(u[idx],v[idx])))
        if len(pts)>len(best): best=pts
    method='SIFT'
    if len(best)<6:
        from patches import search
        hit=search(a,b)
        if hit:
            score,best=hit
            method=f'局部相关 {score:.3f}，矩形角点'
    if len(best)<6 and method=='SIFT': return ('特征不足' if da is None or len(ka)<6 or db is None or len(kb)<6 else '未达阈值'),[],None,"未匹配"
    out=np.zeros((max(len(a),len(b)),a.shape[1]+b.shape[1]+16,3),np.uint8)
    off=a.shape[1]+16
    out[:len(a),:a.shape[1]]=a
    out[:len(b),off:]=b
    for x,y,i,j in best[::math.ceil(len(best)/12)]:
        c.line(out,(x,y),(i+off,j),(0,220,255),1,c.LINE_AA)
    for k,dx in [(0,0),(2,off)]:
        x,y,w,h=c.boundingRect(np.int32(best)[:,k:k+2].copy())
        c.rectangle(out,(x+dx,y),(x+dx+w-1,y+h-1),(0,0,255),2)
    return '待核',best,out,method

def main(src,target):
    esc=html.escape
    blocks=['<meta charset="utf-8"><style>body{max-width:900px;margin:4% auto;font:17px/1.65 sans-serif;color:#123047;padding:12px}section{border-top:1px solid #abc;padding:12px}img{max-width:100%}b{color:#a33724}</style><h1>PaperForensics V5 · 证据复核单</h1>红框为特征点范围或候选窗口，黄线为部分对应点。统计冲突仅在给定假设下成立。低纹理条带、微小重复区域需逐图人工复核。匹配不能证明造假，未检出也不能排除。']
    root=Path(src).resolve().parent
    records=[]
    with open(src,encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            pic=''
            try:
                if r['kind']=='image':
                    import cv2 as c
                    def read(name):
                        path=(root/name).resolve()
                        if not path.is_relative_to(root): raise ValueError('path')
                        im=c.imread(str(path))
                        if im is None: raise ValueError('image')
                        return im
                    state,pts,out,method=compare(read(r['value']),read(r['df']))
                    detail=f'{method} · {len(pts)} 个通过筛选的对应点'
                    if out is not None:
                        pic='<img alt="特征匹配" src="data:image/png;base64,'+base64.b64encode(c.imencode('.png',out)[1]).decode()+'">'
                        r['xyXY']=pts
                else:
                    state,detail=test(*(r[k] for k in ('kind','value','df','df2','op','p')))
            except Exception as e:
                state,detail='未核实',str(e)
            label=" · ".join(str(v) for k,v in r.items() if k not in ("xyXY","expected") and v)
            if r.get("expected"): label+=" ｜测试预期 "+r["expected"]+("（不符）" if state!=r["expected"] else "")
            blocks.append(f'<section><b>{state}</b>　{esc(label)}<br>{esc(detail)}<br>{pic}</section>')
            records.append(dict(r,status=state,result=detail))
    if not records: raise ValueError('empty manifest')
    Path(target+'.html').write_text('\n'.join(blocks),encoding='utf8')
    Path(target+'.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__': main(*sys.argv[1:])
