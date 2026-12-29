"""Offline review of bitmaps, ordered numerical channels and reviewed references."""
import argparse,hashlib,html,json,io,csv,re,unicodedata
from pathlib import Path
import fitz
from triage14 import domains,compare,clone12,cv,np

def caption(page,xref):
    rects=page.get_image_rects(xref)
    if len(rects)!=1:return ''
    r=rects[0]
    matches=[]
    for l,t,right,_,s,*_ in page.get_text('blocks'):
        if -4<=t-r.y1<=70 and min(right,r.x1)>max(l,r.x0) and re.match(r'\s*(?:Fig(?:ure)?\.?|图)\s*\d',s,re.I):
            matches.append(' '.join(s.split())[:320])
    return matches[0] if len(matches)==1 else ''

def interpret(cap):
    s=unicodedata.normalize('NFKC',cap)
    if not re.search(r'\bcircuits?\b|resistor|capacitor|transistor|电路',s,re.I):
        s=re.sub(r'\bschematics?\b','diagram',s,flags=re.I)
    if re.search(r'\blayout\b|floor plan|hardware setup|measurement scenario',s,re.I):s+=' diagram'
    if re.search(r'\bplot(?:s|ted)?\b|histogram',s,re.I):s+=' curve'
    return s

def pdf(data,out,limit):
    rows={}
    with fitz.open(stream=data,filetype='pdf') as doc:
        fields=domains(' '.join(doc[i].get_text()[:3500] for i in range(min(2,len(doc)))))
        pages=len(doc)
        used=0
        for page in doc:
            for x,_,w,h,*_ in page.get_images(full=True):
                if x in rows:
                    if page.number+1 not in rows[x]['pages']:rows[x]['pages'].append(page.number+1)
                    continue
                row=dict(xref=x,pages=[page.number+1],size=[w,h])
                rows[x]=row
                if min(w,h)<32 or w*h>16000000:row['state']='尺寸限制';continue
                if used>=limit:row['state']='超过上限';continue
                used+=1
                try:
                    try:cap=caption(page,x)
                    except Exception:cap=''
                    row['caption']=cap
                    raw=doc.extract_image(x)['image']
                    row['sha256']=hashlib.sha256(raw).hexdigest()
                    row.update(compare(clone12.read(raw),interpret(cap),out/str(x)))
                except Exception as err:row.update(state='读取或计算失败',error=type(err).__name__)
    return dict(pages=pages,fields=fields,images=list(rows.values()))

def save(result,out):
    (out/'review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    esc=lambda v:html.escape(str(v))
    page="""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>论文复核记录</title>
<style>body{max-width:900px;margin:3% auto;padding:0 4%;color:#173546;font:16px/1.65 system-ui;overflow-wrap:anywhere}h2{font-size:20px;color:#06635c}img{width:48%;vertical-align:top}pre{white-space:pre-wrap;overflow-wrap:anywhere}article{border-top:1px solid #bad2cf;margin-top:20px}</style><h1>论文复核记录</h1>"""
    page+=f'<p>{esc(result["file"])} · <a href="review.json">明细与指纹</a></p>'
    for item in result.get('fields',[]):page+=f'<p>{esc(item["field"])} · {esc(item["check"])}</p>'
    if 'images' in result:
        page+='<p>左为 V12，右为 V13 主掩膜。位置重合只表示两端落在掩膜内，两个版本共享算法。逐项核对原页、图注、公共背景与对照。图种和专业均为候选。矢量图未检查。</p>'
    for row in result.get('images',[]):
        x=row['xref']
        page+=f'<article><h2>页 {row["pages"]} · 对象 {x} · {esc(row["state"])}</h2>'
        if 'route' in row:
            c=row['route']
            page+=f'<p>{esc(" / ".join(c["types"]))}（{c["basis"]}） · {esc(" ".join(c["checks"]))}</p><p>{esc(row["caption"])}</p>'
            page+=f'<p>落入掩膜 {row["covered"]}/{row["pairs"]} 对 · 主组 {row["groups"]} · 次级 {row["secondary"]} · <a href="{x}/original.png">原始位图</a></p>'
            page+=f'<img loading="lazy" alt="V12" src="{x}/v12.png"> <img loading="lazy" alt="V13" src="{x}/mask.png">'
        page+='</article>'
    for title in ['说明','数据复核','引用复核']:
        if title in result:
            page+=f'<h2>{title}</h2>'
            for row in result[title]:
                page+='<article>'+''.join(f'<p><b>{esc(k)}</b>　{esc(v)}</p>' for k,v in row.items())+'</article>'
    (out/'report.html').write_text(page+'</html>',encoding='utf8')

def main():
    cv.setNumThreads(1)
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['pdf','data','refs'])
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--limit',type=int,default=8,choices=range(1,49))
    args=p.parse_args()
    data=args.source.read_bytes()
    result=dict(file=args.source.name,sha256=hashlib.sha256(data).hexdigest())
    args.output.mkdir(parents=True)
    if args.mode=='pdf':result.update(pdf(data,args.output,args.limit))
    else:
        from checks14 import signals,references
        result.update((signals if args.mode=='data' else references)(data))
    save(result,args.output)
if __name__=='__main__':main()
