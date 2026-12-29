"""Local cross-document comparison. Coordinates refer to the resized bitmaps."""
import argparse,base64,hashlib,html,itertools,json
from pathlib import Path
import cv2 as cv
import numpy as np
import fitz
from audit import compare
from evidence import image

def classify(a,b,points):
    notes=[]
    for im,k in ((a,0),(b,2)):
        h,w=im.shape[:2]
        x,y,u,v=cv.boundingRect(np.int32(points)[:,k:k+2].copy())
        gray=cv.cvtColor(im[y:y+v,x:x+u],cv.COLOR_BGR2GRAY)
        if ((x+u<=.2*w or x>=.8*w or y+v<=.2*h or y>=.8*h)
                and u*v<.15*w*h):
            notes.append('边缘小区域')
        if np.mean((gray<12)|(gray>243))>.82:
            notes.append('大面积近黑白')
    return '、'.join(dict.fromkeys(notes))

def extract(path,limit):
    data=path.read_bytes()
    rec=dict(name=path.name,sha256=hashlib.sha256(data).hexdigest(),eligible=0,failed=[],selected=[])
    seen=set()
    with fitz.open(stream=data,filetype='pdf') as doc:
        for page in doc:
            for x,_,w,h,*_ in page.get_images(full=True):
                if x in seen or min(w,h)<96 or w*h>6000000:continue
                seen.add(x)
                rec['eligible']+=1
                if len(rec['selected'])>=limit:continue
                tag=f'p.{page.number+1} xref {x}'
                try:
                    a=image(doc.extract_image(x)['image'])
                    s=min(1,800/max(a.shape[:2]))
                    if s<1:a=cv.resize(a,None,fx=s,fy=s,interpolation=cv.INTER_AREA)
                    rec['selected'].append((tag,a))
                except Exception:rec['failed'].append(tag)
    return rec

def run(paths,out,limit=8):
    if not 1<=limit<=24 or len(paths)<2:raise ValueError('至少两篇论文，每篇选取 1–24 幅')
    docs=[extract(p,limit) for p in paths]
    if len({d['sha256'] for d in docs})!=len(docs):raise ValueError('输入中有相同 PDF')
    pairs=sum(len(a['selected'])*len(b['selected']) for a,b in itertools.combinations(docs,2))
    if pairs>1500:raise ValueError('超过 1500 对，请分批或降低 --limit')
    result=dict(documents=[],pairs=pairs,insufficient=0,failed=[],matches=[])
    cards=[]
    for i,d in enumerate(docs,1):
        result['documents'].append(dict(d,id=i,selected=[(tag,im.shape[1],im.shape[0]) for tag,im in d['selected']]))
    for (i,a),(j,b) in itertools.combinations(enumerate(docs,1),2):
        for (u,x),(v,y) in itertools.product(a['selected'],b['selected']):
            loc=f'#{i} {u} ↔ #{j} {v}'
            try:
                state,pts,pic,method=compare(x,y,enhanced=True)
                if state=='特征不足':result['insufficient']+=1
                if state!='待核':continue
                reason=classify(x,y,pts)
                label='检查图例或背景 · '+reason if reason else '核对图像内容'
                encoded=base64.b64encode(cv.imencode('.jpg',pic)[1]).decode()
                result['matches'].append(dict(location=loc,method=method,label=label,points=pts))
                cards.append((bool(reason),f'<article><b>{label}</b><p>{loc} · {method}</p><img src="data:image/jpeg;base64,{encoded}"></article>'))
            except Exception as err:result['failed'].append([loc,type(err).__name__])
    meta=html.escape(json.dumps({k:v for k,v in result.items() if k!='matches'},ensure_ascii=False,indent=2))
    page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>跨论文图像复核</title>
<style>body{margin:4% auto;padding:0 4%;max-width:1050px;color:#153341;background:#f1f5f6;font:16px/1.6 sans-serif}article,details{background:white;padding:18px;margin:18px 0;border-radius:12px}img{width:100%}b{color:#00665d}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>
<h1>跨论文图像复核</h1><p>红框为匹配点范围，黄线连接抽样对应点。核对图注、共用对照和授权复用。背景分组可能包含真实数据。未命中不能排除复用。</p>"""
    names=''.join(f"<li>{html.escape(d['name'])} · 选取 {len(d['selected'])} / {d['eligible']}，读取失败 {len(d['failed'])}</li>" for d in docs)
    page+=f"<ol>{names}</ol>计划 {pairs} 对 · 候选 {len(cards)} · 特征不足 {result['insufficient']} · 比对失败 {len(result['failed'])}<details><summary>覆盖与文件指纹</summary><pre>{meta}</pre></details>"
    out.mkdir(parents=True,exist_ok=False)
    (out/'review.html').write_text(page+''.join(c for _,c in sorted(cards,key=lambda p:p[0]))+'</html>',encoding='utf8')
    (out/'matches.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('output',type=Path)
    ap.add_argument('papers',nargs='+',type=Path)
    ap.add_argument('--limit',type=int,default=8)
    args=ap.parse_args()
    run(args.papers,args.output,args.limit)
