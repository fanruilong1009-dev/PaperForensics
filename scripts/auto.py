"""Offline triage of one paper and calibrated, cropped technical images."""
import base64,hashlib,math,re,sys,io,shutil,subprocess
from pathlib import Path
import numpy as np
import cv2 as cv
import fitz
from evidence import SKIP,FLAG,INFO,OK,report,image
from audit import compare

NUMBER=r'(?:\d+(?:\.\d+)?|\.\d+)'
broken=re.compile(r'(?<!\w)F\s*\(\s*\d+\s*,\s*\d+\s*\)\s*(?:=\s*'+NUMBER+r'\s*,?\s*[pP]\s*,\s*'+NUMBER+r'|5'+NUMBER+r'\s*,\s*[pP]5'+NUMBER+r')')
component=re.compile(r'(?<!\w)([RCL]\d{1,4})\s*[:=]?\s*('+NUMBER+r')\s*([pnuµμmkMG]?)(Ω|ohms?|F|H)(?!\w)')
prefix={'':1,'p':1e-12,'n':1e-9,'u':1e-6,'µ':1e-6,'μ':1e-6,'m':.001,'k':1000,'M':1e6,'G':1e9}

def circuit(text,loc):
    parts={};rows=[]
    for ref,n,scale,u in component.findall(text):
        if {'R':'Ω','C':'F','L':'H'}[ref[0]]!=('Ω' if u.startswith('ohm') else u):continue
        val=float(n)*prefix[scale]
        if not math.isfinite(val):continue
        parts.setdefault(ref,{})[f'{val:.12g}']=n+scale+u
    for ref,vals in parts.items():
        rows.append([FLAG if len(vals)>1 else INFO,loc,ref+' = '+', '.join(vals.values())[:180],
        '同页同位号出现多个值，先排除不同电路、参数扫描及识别错误。' if len(vals)>1 else '元件标注候选，需查图中连接与单位。'])
    if len(parts)==2 and {r[0] for r in parts}=={'R','C'} and all(len(v)==1 for v in parts.values()) and re.search(r'\bRC\b',text,re.I):
        product=math.prod(float(next(iter(v))) for v in parts.values())
        if product>0 and math.isfinite(product):
            rows.append([INFO,loc,'假设理想单极点 RC',f'1/(2πRC) = {1/(2*math.pi*product):.7g} Hz。未识别实际拓扑，须确认负载。'])
    return rows

def engineering(text,loc):
    rows=circuit(text,loc)
    for m in re.finditer(r'(?<!\w)T\s*=\s*('+NUMBER+r')\s*(m|u|µ|μ|n)?s\s*[,;，]\s*f\s*=\s*('+NUMBER+r')\s*(k|M|G)?Hz\b',text):
        a,b,c,d=m.groups()
        product=float(a)*prefix[b or '']*float(c)*prefix[d or '']
        if not math.isfinite(product) or product<=0:continue
        rows.append([FLAG if abs(product-1)>.05 else OK,loc,m.group(),f'若为同一周期信号，T × f 应为 1；当前 {product:.5g}，筛查阈值 5%。'])
    for m in re.finditer(r'(?:2θ|2theta)\s*=\s*('+NUMBER+r')\s*(?:°|deg)\s*[,;，]\s*(?:λ|lambda)\s*=\s*('+NUMBER+r')\s*(nm|Å)\s*[,;，]\s*d\s*=\s*('+NUMBER+r')\s*(nm|Å)',text,re.I):
        angle,w,u,d,v=m.groups()
        if not 0<float(angle)<180 or min(float(w),float(d))<=0:continue
        calc=float(w)*(1 if u.lower()=='nm' else .1)/(2*math.sin(math.radians(float(angle)/2)))
        claim=float(d)*(1 if v.lower()=='nm' else .1)
        rows.append([FLAG if abs(calc-claim)>.02*calc else OK,loc,m.group(),f'布拉格一级衍射 d={calc:.6g} nm，筛查阈值 2%。确认峰归属、波长与级次。'])
    return rows

def technical(im,kind,span=None):
    h,w=im.shape[:2]
    if kind=='schematic':
        if not shutil.which('tesseract'):return [[SKIP,'OCR','未安装 Tesseract','可改用带文字层的 PDF。']],None
        proc=subprocess.run(['tesseract','stdin','stdout','-l','eng','--psm','11'],input=cv.imencode('.png',im)[1].tobytes(),capture_output=True,timeout=20)
        txt=proc.stdout.decode('utf8','replace')
        rows=circuit(txt,'OCR')
        return rows or [[SKIP,'OCR','未识别带单位的 R/C/L 标注','请提供清晰的英文位号与数值，检查 OCR 语言包。']],None
    if span in (None,''):raise ValueError('请提供标定值')
    span=float(span)
    if not math.isfinite(span) or span<=0:raise ValueError('需输入正数标定值')
    if kind=='scope':
        mask=cv.cvtColor(im,cv.COLOR_BGR2HSV)
        selected=(mask[:,:,1]>110)&(mask[:,:,2]>125)
        ys=np.array([np.median(np.where(col)[0]) if col.any() else np.nan for col in selected.T])
        valid=np.flatnonzero(np.isfinite(ys))
        if len(valid)<w*.90 or np.diff(valid).max()>w*.04:raise ValueError('需裁取覆盖全宽的单一彩色波形')
        signal=-np.interp(np.arange(w),valid,ys)
        low,high=np.percentile(signal,[5,95])
        if high-low<h*.1:raise ValueError('波形幅度不足')
        ready=False;cross=[]
        for i,y in enumerate(signal):
            if y<low+.35*(high-low):ready=True
            if ready and y>=low+.65*(high-low):ready=False;cross.append(i)
        if len(cross)<4:raise ValueError('少于四个上升沿，无法稳定估计')
        gaps=np.diff(cross);period=float(np.median(gaps))
        if period<8 or np.max(abs(gaps-period))>.1*period:raise ValueError('周期变化较大或分辨率不足')
        for x in cross:cv.line(im,(x,0),(x,h-1),(80,100,255),1)
        rows=[[INFO,'截图','上升沿间隔中位数 %.1f px'%period,f'整幅横跨 {span:g} ms，频率约 {1000*w/(period*span):.6g} Hz。共 {len(cross)} 个上升沿；核对时基和截取范围。']]
    else:
        gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
        candidates=[]
        for mask in (gray<35,gray>220):
            _,_,stats,_=cv.connectedComponentsWithStats(mask.astype('uint8'))
            for x,y,b,t,area in stats[1:]:
                if y>h*.60 and .08*w<=b<=.65*w and 2<=t<=h*.06 and b>=8*t and area>.92*b*t:
                    candidates.append((x,y,b,t))
        if len(candidates)!=1:raise ValueError('底部标尺候选不唯一或缺失，不能标定')
        x,y,b,t=candidates[0];cv.rectangle(im,(x-3,y-3),(x+b+3,y+t+3),(0,50,255),2)
        rows=[[INFO,'标尺候选',f'宽度 {b} px，标注 {span:g} µm',f'换算 {span*1000/b:.6g} nm/px。核对红框是否为真实标尺及图像缩放。']]
    return rows,cv.imencode('.png',im)[1].tobytes()

def pack(label,rows,pic=None):
    return dict(rows=[[f'E{i:03} · {st} · {loc}',a,b] for i,(st,loc,a,b) in enumerate(rows,1)],
                pic=base64.b64encode(pic or b'').decode(),pdf=base64.b64encode(report([(label,rows,pic)])).decode())
def tool(data,kind,span):
    if kind not in ('schematic','scope','scale'):raise ValueError('未知类型')
    try:rows,pic=technical(image(data),kind,span)
    except (ValueError,subprocess.TimeoutExpired) as exc:rows,pic=[[SKIP,'图片','未能可靠读取',str(exc)]],None
    rows.append([INFO,'输入','SHA-256',hashlib.sha256(data).hexdigest()])
    return pack('工程图专项复核',rows,pic)

def excerpt(page,raw):
    parts=[]
    for box in page.search_for(raw)[:4]:
        if box.width>300 or box.height>30:continue
        pix=page.get_pixmap(matrix=fitz.Matrix(4,4),clip=box+(-.5,-1,.5,1),colorspace=fitz.csGRAY)
        if pix.width and pix.height:
            parts.append(np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width))
    if not parts:return None
    strip=np.full((max(len(x) for x in parts),sum(x.shape[1]+5 for x in parts)),255,np.uint8)
    x=0
    for part in parts:
        strip[:len(part),x:x+part.shape[1]]=part;x+=part.shape[1]+5
    return strip

def contact(snips):
    if not snips:return None
    out=np.full((len(snips)*85,840),255,np.uint8)
    for i,(ref,part) in enumerate(snips):
        k=min(650/part.shape[1],68/len(part))
        a=cv.resize(part,None,fx=k,fy=k)
        y=i*85
        cv.putText(out,ref,(8,y+42),cv.FONT_HERSHEY_SIMPLEX,.65,40,1,cv.LINE_AA)
        out[y:y+len(a),180:180+a.shape[1]]=a
    return cv.imencode('.png',out)[1].tobytes()

def screen(data,extract,enhanced=True):
    snips=[]
    stats=[];hints=[];details=[];images=[];seen={};missing=0;placements=0;invalid=0
    for pg,src,note in extract(data):
        if '候选等式' in note:hints.append([INFO,f'p.{pg}',src,note]);continue
        if src=='无文本层':missing+=1
        status=SKIP if '未核实' in note or src=='无文本层' else FLAG if '冲突' in note else INFO
        stats.append([status,f'p.{pg}',src,note])
    with fitz.open(stream=data,filetype='pdf') as doc:
        pages=len(doc)
        for page in doc:
            loc=f'p.{page.number+1}';text=page.get_text()
            for m in broken.finditer(text):
                ref=loc
                if len(snips)<5 and len(m.group())<180:
                    cut=excerpt(page,m.group())
                    if cut is not None:
                        ref=f'R{len(snips)+1} '+loc
                        snips.append((ref,cut))
                details.append([SKIP,ref,'疑似符号损坏：'+' '.join(m.group().split())[:140],'需查看原页的等号或不等号，不自动补写统计结论。'])
            details.extend(engineering(text,loc))
            for tag,pattern,note in [('电路',r'\bschematic\b|电路图','裁取电路图核对元件位号。'),('示波器',r'oscilloscope|示波器','提供单通道波形与裁切后的完整时间跨度。'),('材料表征',r'\b(?:SEM|TEM|XRD)\b|显微图','核对是否为显微图、比例尺或衍射谱。')]:
                if re.search(pattern,text):hints.append([INFO,loc,tag+'关键词',note+' 关键词本身不构成证据。'])
            for xref in dict.fromkeys(t[0] for t in page.get_images(full=True) if min(t[2:4])>=96 and t[2]*t[3]<=6000000):
                placements+=1;tag=f'{loc} xref {xref}'
                try:
                    if xref in seen:
                        details.append([INFO,tag,'同一嵌入对象也见 '+seen[xref],'请排除页眉、图例和声明过的复用。']);continue
                    seen[xref]=tag
                    if len(images)>=8:continue
                    obj=doc.extract_image(xref)
                    if not obj:raise ValueError()
                    arr=image(obj['image'])
                    if max(arr.shape[:2])>640:
                        ratio=640/max(arr.shape[:2]);arr=cv.resize(arr,None,fx=ratio,fy=ratio,interpolation=cv.INTER_AREA)
                    images.append((tag,arr))
                except Exception:invalid+=1
    pairs=0;fails=0
    for i,(a,x) in enumerate(images):
        for b,y in images[i+1:]:
            try:
                state,pts,_,method=compare(x,y,enhanced=enhanced)
                pairs+=1
                if state=='待核' and enhanced:
                    from regions import classify
                    reason=classify(x,y,pts)
                    if reason:
                        details.append([INFO,a+' / '+b,method+' · '+reason,'另核图例或背景，仍可能为实验数据。'])
                        continue
                if state=='待核':details.append([FLAG,a+' / '+b,method,'整幅位图候选，排除共享文字与对照。请用原图在图片比对页定位。'])
                if state=='特征不足':fails+=1
            except Exception:fails+=1
    flags=[r for r in stats+details if r[0] in (FLAG,SKIP)]
    other=[r for r in stats+details if r[0] not in (FLAG,SKIP)]+hints
    total=len(flags)+len(other)
    summary=[[INFO,'覆盖',f'{pages} 页，{missing} 页无文字层，{sum("p≈" in r[3] for r in stats)} 条统计复算',f'优先复核或缺材料 {len(flags)} 项。单侧检验、自由度舍入、校正均可能解释差异。'],
    [INFO,'图片',f'合尺寸位图对象 {len(seen)} 个，选取 {len(images)} 个，完成 {pairs} 对',f'仅前 8 个可读独立对象，短边至少 96 px，至多 600 万像素。读取失败 {invalid} 个，特征不足或计算失败 {fails} 对。矢量图、图内局部复制未覆盖。'],
    [INFO,'范围','离线初筛，未联网、未读取外部数据',f'候选与复算结果 {total} 项，按优先顺序显示前 300 项。公式候选未自动证明；实测波形与显微标定需另行提供校准值。'],
    [INFO,'输入','SHA-256',hashlib.sha256(data).hexdigest()]]
    return pack('单篇论文自动初筛',summary+(flags+other)[:300],contact(snips))
if __name__=='__main__':
    from desk import pdf
    result=screen(Path(sys.argv[1]).read_bytes(),pdf)
    Path(sys.argv[2]).write_bytes(base64.b64decode(result['pdf']))
