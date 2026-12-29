"""Additional PDF pass for within-bitmap copies. No network access."""
import argparse,base64,html,json,hashlib
from pathlib import Path
import fitz
from clone12 import detect,read,cv

def screen(path,out,limit=8):
    if not 1<=limit<=48:raise ValueError('limit 1–48')
    data=path.read_bytes()
    rows=[]
    cards=[]
    seen={}
    used=0
    with fitz.open(stream=data,filetype='pdf') as doc:
        for page in doc:
            for x,_,w,h,*_ in page.get_images(full=True):
                if x in seen:
                    if page.number+1 not in seen[x]['pages']:seen[x]['pages'].append(page.number+1)
                    continue
                r=dict(xref=x,pages=[page.number+1],size=[w,h])
                seen[x]=r
                rows.append(r)
                if min(w,h)<32 or w*h>16000000:r['status']='unsupported';continue
                if used>=limit:r['status']='limit';continue
                used+=1
                try:
                    bitmap=doc.extract_image(x)['image']
                    r['sha256']=hashlib.sha256(bitmap).hexdigest()
                    result,view=detect(read(bitmap))
                    r.update(result)
                    if result['points']:
                        ratio=min(1,1200/max(w,h))
                        if ratio<1:view=cv.resize(view,None,fx=ratio,fy=ratio,interpolation=cv.INTER_AREA)
                        img=base64.b64encode(cv.imencode('.jpg',view)[1]).decode()
                        label='局部窗口' if r['method']=='local' else '关键点'
                        cards.append(f'<h2>第 {page.number+1} 页 · xref {x} · {label}</h2><img src="data:image/jpeg;base64,{img}">')
                except Exception as e:r.update(status='failed',error=type(e).__name__)
    result=dict(file=path.name,sha256=hashlib.sha256(data).hexdigest(),limit=limit,images=rows)
    scored=sum(r['status'] in ('candidate','no_candidate') for r in rows)
    labels={'candidate':'待核','no_candidate':'未提示','insufficient':'特征不足','failed':'失败','unsupported':'尺寸不支持','limit':'超过上限'}
    details=''.join(f"<tr><td>{', '.join(map(str,r['pages']))}</td><td>{r['xref']}</td><td>{labels[r['status']]}</td></tr>" for r in rows)
    page=f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>图内复制初筛</title>
<style>body{{margin:4% auto;max-width:900px;padding:0 4%;font:16px/1.6 sans-serif;color:#173342;overflow-wrap:anywhere}}img,table{{width:100%}}td,th{{padding:6px;border-bottom:1px solid #abc;text-align:left}}</style>
<h1>图内复制初筛</h1>{html.escape(path.name)} · {len(rows)} 个独立位图对象 · {scored} 个可评分 · {len(cards)} 个候选
<p>红蓝轮廓为匹配范围，黄线示意对应位置。局部窗口内的点由几何变换生成。请回看原图，排除重复结构、图例和已披露的复用。每图仅显示首个候选。未覆盖矢量图，未提示不能排除复制。</p>
{''.join(cards)}<h2>检查范围</h2><table><tr><th>页码</th><th>xref</th><th>状态</th></tr>{details}</table></html>"""
    out.mkdir(parents=True)
    (out/'report.html').write_text(page,encoding='utf8')
    (out/'results.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    return result

if __name__=='__main__':
    cv.setNumThreads(1)
    p=argparse.ArgumentParser()
    p.add_argument('pdf',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--limit',type=int,default=8)
    args=p.parse_args()
    screen(args.pdf,args.output,args.limit)
