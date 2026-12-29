"""Inspect embedded bitmaps and preserve individual same-size binary masks."""
from clone13 import read,export,cv,Path,hashlib,json
import fitz,html,argparse

def screen(path,out,limit=8):
    if not 1<=limit<=48:raise ValueError('limit 1–48')
    data=path.read_bytes()
    out.mkdir(parents=True)
    rows={}
    used=0
    with fitz.open(stream=data,filetype='pdf') as doc:
        pages=len(doc)
        for page in doc:
            for x,_,w,h,*_ in page.get_images(full=True):
                if x in rows:
                    if page.number+1 not in rows[x]['pages']:rows[x]['pages'].append(page.number+1)
                    continue
                r=dict(xref=x,pages=[page.number+1],size=[w,h])
                rows[x]=r
                if min(w,h)<32 or w*h>16000000:r['status']='unsupported';continue
                if used>=limit:r['status']='limit';continue
                used+=1
                try:
                    bitmap=doc.extract_image(x)['image']
                    r['sha256']=hashlib.sha256(bitmap).hexdigest()
                    r.update(export(read(bitmap),out/str(x)))
                except Exception as err:r.update(status='failed',error=type(err).__name__)
    result=dict(file=path.name,pages=pages,sha256=hashlib.sha256(data).hexdigest(),limit=limit,images=list(rows.values()))
    (out/'results.json').write_text(json.dumps(result,indent=2))
    labels={'candidate':'待核','no_candidate':'未提示','insufficient':'特征不足','failed':'失败','unsupported':'尺寸不支持','limit':'超过上限'}
    page=f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>图内复核</title><style>body{{max-width:850px;margin:auto;padding:4%;font:16px/1.65 sans-serif;color:#183844}}img{{max-width:100%}}section{{border-top:1px solid #ccd;margin-top:18px}}</style>
<h1>{html.escape(path.name)}</h1>共 {pages} 页，{len(rows)} 个独立位图。红色为疑似重合纹理，掩膜仅估计范围。另列的背景或条带候选也可能包含有效数据，请按坐标复查原件。未检查矢量图，未命中不能排除复制。"""
    for x,r in rows.items():
        page+=f"<section><h2>页 {r['pages']} · xref {x} · {labels[r['status']]}</h2>"
        if 'regions' in r:
            page+=f"""匹配组 {len(r['regions'])} · 另核候选 {len(r['secondary'])} · <a href="{x}/mask.png">二值掩膜</a> · <a href="{x}/result.json">坐标</a>"""
            if r['regions'] or r['secondary']:page+=f'<p><img loading="lazy" src="{x}/overlay.png"></p>'
        page+='</section>'
    (out/'report.html').write_text(page+'</html>',encoding='utf8')
    return result
if __name__=='__main__':
    cv.setNumThreads(1)
    p=argparse.ArgumentParser()
    p.add_argument('pdf',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--limit',type=int,default=8)
    a=p.parse_args()
    screen(a.pdf,a.output,a.limit)
