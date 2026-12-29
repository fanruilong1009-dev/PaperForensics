"""Local, bounded checks. Each record carries disposition, locator and evidence."""
import ast,csv,io,json,math,re,hashlib,base64
from itertools import combinations
from pathlib import Path
import numpy as np
import fitz

OK='本项相容'
FLAG='待复核'
SKIP='材料不足'
FAIL='条件下冲突'
INFO='记录'
ZERO=(0,)*7
UNITS={s:tuple(int(i==j) for i in range(7)) for j,s in enumerate('kg m s A K mol cd'.split())}
UNITS.update(rad=ZERO,Hz=(0,0,-1,0,0,0,0),N=(1,1,-2,0,0,0,0),Pa=(1,-1,-2,0,0,0,0),
 J=(1,2,-2,0,0,0,0),W=(1,2,-3,0,0,0,0),V=(1,2,-3,-1,0,0,0),C=(0,0,1,1,0,0,0),
 ohm=(1,2,-3,-2,0,0,0),F=(-1,-2,4,2,0,0,0),H=(1,2,-2,-2,0,0,0),T=(1,0,-2,-1,0,0,0))
for suffix in ['Hz','V','A','m','s','ohm','F','H','W','Pa','N','J']:
    for prefix in ['p','n','u','m','k','M','G']:
        UNITS[prefix+suffix]=UNITS[suffix]
UNITS['g']=UNITS['kg']
class Conflict(ValueError):pass
def fmt(v):
    return ' '.join(k if n==1 else f'{k}^{n}' for k,n in zip('kg m s A K mol cd'.split(),v) if n) or '1'
def dimension(text,scope):
    text=text.strip().replace('^','**').replace('Ω','ohm').replace('µ','u').replace('μ','u')
    if len(text)>250:raise ValueError('表达式过长')
    def walk(t):
        if isinstance(t,ast.Name):
            if t.id not in scope:raise ValueError('未声明 '+t.id)
            return scope[t.id]
        if isinstance(t,ast.Constant) and type(t.value) in (int,float):return ZERO
        if isinstance(t,ast.UnaryOp) and isinstance(t.op,(ast.USub,ast.UAdd)):return walk(t.operand)
        if isinstance(t,ast.BinOp):
            a=walk(t.left)
            if isinstance(t.op,ast.Pow):
                n=ast.literal_eval(t.right)
                if type(n)!=int or abs(n)>12:raise ValueError('需要小整数指数')
                return tuple(n*i for i in a)
            b=walk(t.right)
            if isinstance(t.op,(ast.Add,ast.Sub)):
                if a!=b:raise Conflict(f'加减两项 {fmt(a)} 与 {fmt(b)} 量纲不同')
                return a
            if isinstance(t.op,(ast.Mult,ast.Div)):
                return tuple(i+(j if isinstance(t.op,ast.Mult) else -j) for i,j in zip(a,b))
        raise ValueError('仅支持四则运算及整数幂')
    return walk(ast.parse(text,mode='eval').body)
def units(data):
    rows=[]
    for i,line in enumerate(data.decode('utf-8-sig').splitlines(),1):
        if not line.strip():continue
        loc='L'+str(i)
        try:
            loc,expr,decl=map(str.strip,line.split('|'))
            scope={}
            for part in decl.split(','):
                name,unit=map(str.strip,part.split(':'))
                if not name.isidentifier() or name in scope or not unit:raise ValueError('名称重复或缺失')
                scope[name]=dimension(unit,UNITS)
            a,b=expr.split('=')
            x,y=dimension(a,scope),dimension(b,scope)
            rows.append([OK if x==y else FAIL,loc,expr,f'左侧 {fmt(x)} ｜ 右侧 {fmt(y)}。仅比较量纲，未核对倍率、常数或数值。'])
        except Conflict as e:rows.append([FAIL,loc,line,str(e)])
        except (ValueError,SyntaxError,RecursionError) as e:rows.append([SKIP,loc,line,str(e)])
    return rows

def series(data):
    reader=csv.reader(io.StringIO(data.decode('utf-8-sig')))
    head=next(reader,[])
    if not 1<=len(head)<=16 or len(set(head))!=len(head) or not all(head):raise ValueError('需要 1–16 个唯一列名')
    values=[]
    for n,line in enumerate(reader,2):
        if n>50001 or len(line)!=len(head):raise ValueError(f'第 {n} 条记录列数错误或超过五万行')
        values.append([float(x) for x in line])
    a=np.array(values)
    if len(a)<12 or not np.isfinite(a).all() or np.abs(a).max()>1e60:raise ValueError('需要至少12行有限数值，绝对值不得超过 1e60')
    rows=[[INFO,'CSV',f'{len(a)} 行 × {len(head)} 列','按原顺序比较，记录序号含表头。须排除周期信号、派生列、量化及共用输入。']]
    good=[]
    for k,col in enumerate(a.T):
        if np.ptp(col)==0:
            rows.append([SKIP,head[k],'常量列','未计算相关系数']);continue
        good.append(k)
        seen={}
        for i in range(len(col)-5):
            key=col[i:i+6].tobytes()
            j=seen.setdefault(key,i)
            if i-j>=6:
                rows.append([FLAG,head[k],f'记录 {j+2}–{j+7} 与 {i+2}–{i+7}','两段不重叠的连续 6 个读数完全一致。每列仅列首例。'])
                break
        diff=np.diff(col)
        if np.allclose(diff,diff[0],rtol=1e-9,atol=0):
            rows.append([FLAG,head[k],'近似等步长序列',f'增量 {diff[0]:.8g}。核对是否为设定值或时间轴。'])
    for i,j in combinations(good,2):
        x,y=a[:,i],a[:,j]
        r=np.corrcoef(x,y)[0,1]
        if not np.isfinite(r):rows.append([SKIP,head[i]+' / '+head[j],'数值精度不足','请先缩放']);continue
        if abs(r)>=.995:
            rows.append([FLAG,head[i]+' / '+head[j],f'Pearson r = {r:.7f}',f'n={len(x)}。阈值 |r| ≥ 0.995，仅作筛查，不推断因果。'])
    if len(rows)==1:rows.append([INFO,'CSV','未触发筛查阈值','不能据此确认数据来源。'])
    return rows

def graph(data):
    doc=json.loads(data.decode('utf-8-sig'))
    papers=doc['papers']
    if not 1<=len(papers)<=40:raise ValueError('每批 1–40 篇')
    ids={p['id'] for p in papers}
    if len(ids)!=len(papers):raise ValueError('论文 ID 重复')
    edges=set();owners={};rows=[]
    for p in papers:
        name=p['id']
        for k,kind in [('authors','作者'),('cites','引用'),('datasets','数据')]:
            seq=p.get(k,[])
            if not isinstance(seq,list) or len(seq)>100:raise ValueError('字段需为列表，每项最多100个标识')
            for v in seq:
                if not isinstance(v,str) or not v.strip():raise ValueError('标识不能为空')
                edges.add((name,kind,v))
                if kind=='数据':owners.setdefault(v,set()).add(name)
    for k,v in owners.items():
        if len(v)>1:rows.append([INFO,' / '.join(sorted(v)),'共同数据标识 '+k,'核查是否声明共享数据、分析是否独立。共享本身不是异常。'])
    for name,kind,v in sorted(edges):
        rows.append([INFO,name,kind+' → '+v,'由用户清单提供，身份和来源待核。'])
    if not edges:raise ValueError('未提供关系')
    return rows

def image(data):
    from PIL import Image
    import cv2 as cv
    with Image.open(io.BytesIO(data)) as im:
        if im.width*im.height>8000000 or min(im.size)<48:raise ValueError('图像过大或边长小于 48')
        return cv.cvtColor(np.asarray(im.convert('RGB')),cv.COLOR_RGB2BGR)
def trace(im):
    import cv2 as cv
    gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
    mask=gray<128
    ys=[]
    for col in mask.T:
        ii=np.flatnonzero(col)
        ys.append(float(np.median(ii)) if len(ii) and np.ptp(ii)<.18*len(col) else np.nan)
    ok=np.flatnonzero(np.isfinite(ys))
    if len(ok)<.85*len(ys) or np.diff(ok).max()>.05*len(ys):raise ValueError('单线覆盖不足，需裁去坐标轴、图例和多余曲线')
    return np.interp(np.linspace(0,len(ys)-1,256),ok,np.array(ys)[ok])/im.shape[0]
def figures(files):
    import cv2 as cv
    if len(files)!=2:raise ValueError('请选择两张同轴范围的曲线或频谱图')
    plots=[image(d) for d in files]
    rows=[];signals=[]
    for label,im in zip('AB',plots):
        try:signals.append(trace(im))
        except ValueError as e:rows.append([SKIP,label,'无法提取单线',str(e)])
        gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY).astype(float)
        for axis,coord in [(1,'x'),(0,'y')]:
            delta=np.abs(np.diff(gray,axis=axis))
            jump=np.median(delta,axis=1-axis)
            pos=int(jump.argmax())
            if jump[pos]>=max(40,8*np.median(jump)) and 3<pos<len(jump)-4:
                rows.append([FLAG,label,f'{coord}={pos+1} 像素处强边界',f'相邻灰度差中位数 {jump[pos]:.1f}/255。可能是分栏、标线或拼接，须查原图。'])
                if axis:cv.line(im,(pos+1,0),(pos+1,len(im)-1),(30,60,240),2)
                else:cv.line(im,(0,pos+1),(im.shape[1]-1,pos+1),(30,60,240),2)
    if len(signals)==2:
        x,y=signals
        if min(x.std(),y.std())<.01:rows.append([SKIP,'A/B','变化过小','不比较平坦曲线。'])
        else:
            r=np.corrcoef(x,y)[0,1]
            dx,dy=np.diff(x),np.diff(y)
            dr=np.corrcoef(dx,dy)[0,1] if min(dx.std(),dy.std())>1e-8 else 0
            rows.append([FLAG if r>=.99 and dr>=.85 else INFO,'A/B',f'曲线 r={r:.4f}，差分 r={dr:.4f}','横轴归一化至 256 点。双阈值 0.99 / 0.85。核查相同理论曲线、仪器背景和重复使用的原始数据。'])
    view=np.hstack([cv.resize(im,(420,260)) for im in plots])
    if len(signals)==2:
        chart=np.full_like(view,248)
        for s,c in zip(signals,[(130,90,10),(30,100,220)]):
            cv.polylines(chart,[np.int32(np.c_[np.linspace(0,839,256),s*255])],False,c,2,cv.LINE_AA)
        view=np.vstack([view,chart])
    return rows,cv.imencode('.png',view)[1].tobytes()

def network(data):
    papers=json.loads(data.decode('utf-8-sig'))['papers']
    def unique(k):return sorted({v for p in papers for v in p.get(k,[])})
    columns=[unique('authors'),[p['id'] for p in papers],unique('datasets')+['ref '+v for v in unique('cites')]]
    if max(map(len,columns))>20 or any(len(s)>18 for group in columns for s in group):return None
    h=65+max(map(len,columns))*40
    doc=fitz.open()
    page=doc.new_page(width=810,height=h)
    ink=(.07,.22,.31);teal=(0,.43,.37)
    def box(i,j):return fitz.Rect(12+i*270,45+40*j,257+i*270,74+40*j)
    for j,p in enumerate(papers):
        node=box(1,j)
        for k,i in [('authors',0),('datasets',2),('cites',2)]:
            for v in p.get(k,[]):
                target=box(i,columns[i].index(('ref ' if k=='cites' else '')+v))
                page.draw_line((node.x0 if not i else node.x1,node.y0+14),(target.x1 if not i else target.x0,target.y0+14),color=teal if k=='datasets' else (.48,.58,.66))
    for i,group in enumerate(columns):
        page.insert_text((12+270*i,27),['AUTHOR','PAPER','DATA / CITED ID'][i],color=teal,fontsize=13)
        for j,v in enumerate(group):
            r=box(i,j)
            page.draw_rect(r,color=None,fill=ink if i==1 else (.91,.95,.96))
            page.insert_text((r.x0+6,r.y0+19),v,fontname='china-s',fontsize=12,color=(1,1,1) if i==1 else ink)
    return page.get_pixmap(matrix=fitz.Matrix(1.4,1.4)).tobytes()

def run(mode,files):
    if mode=='curves':return figures(files)
    rows={'units':units,'series':series,'graph':graph}[mode](files[0])
    if not rows or len(rows)>400:raise ValueError('请提供 1–400 条证据，较大任务请分批')
    return rows,network(files[0]) if mode=='graph' else None

def report(groups,title='PaperForensics  /  V8'):
    doc=fitz.open()
    navy=(.055,.18,.26);teal=(0,.41,.37);red=(.65,.22,.1)
    def text(x,y,s,size=10,color=navy):
        page.insert_text((x,y),s,fontname='china-s',fontsize=size,color=color)
    def new(label):
        nonlocal page
        page=doc.new_page(width=595,height=842)
        page.draw_rect((0,0,595,72),fill=navy,color=None)
        page.insert_text((32,30),title,fontsize=13,color=(1,1,1))
        text(32,55,label,13,(.66,.93,.86))
        page.draw_line((32,790),(560,790),color=(.78,.86,.85))
        text(32,810,'筛查线索需核对原始记录，不能据此推断动机。',9)
        page.insert_text((520,810),f'{len(doc):02d}',fontsize=10)
        return 100
    page=None
    count=0
    for label,rows,pic in groups:
        y=new(label)
        if pic:
            px=fitz.Pixmap(pic)
            height=min(335,526*px.height/px.width)
            page.insert_image((32,y,558,y+height),stream=pic)
            y+=height+25
        step=13 if pic and len(rows)>8 else 16
        for status,loc,claim,detail in rows:
            count+=1
            lines=[]
            for s in [f'E{count:03}   {status}   {loc}',claim,detail]:
                s=' '.join(str(s).split())
                if len(s)>1200:raise ValueError('单条文本过长')
                lines.extend(s[i:i+46] for i in range(0,len(s),46))
            if y+len(lines)*step+10>779:y=new(label)
            for i,s in enumerate(lines):
                if y>770:y=new(label)
                text(32,y,s,10.5 if not i else 10,(red if status in (FLAG,FAIL) else teal) if not i else navy)
                y+=step
            page.draw_line((32,y-5),(558,y-5),color=(.85,.9,.92))
            y+=9 if step==13 else 14
    return doc.tobytes(deflate=True,garbage=4)

TITLES={'units':'量纲核对','series':'读数序列筛查','graph':'作者、论文、数据与引用关系','curves':'曲线与频谱图筛查'}
def bundle(mode,files):
    rows,pic=run(mode,files)
    sources=[[INFO,'输入 '+str(i+1),'SHA-256',hashlib.sha256(d).hexdigest()] for i,d in enumerate(files)]
    return dict(rows=[[f'E{i:03} · {s} · {loc}',claim,detail] for i,(s,loc,claim,detail) in enumerate(rows,1)],
        pic=base64.b64encode(pic or b'').decode(),
        pdf=base64.b64encode(report([(TITLES[mode],rows+sources,pic)])).decode())
if __name__=='__main__':
    import sys
    mode,target,*paths=sys.argv[1:]
    Path(target).write_bytes(base64.b64decode(bundle(mode,[Path(p).read_bytes() for p in paths])['pdf']))
