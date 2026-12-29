"""Local checks. No external calls or untrusted code execution."""
import csv,io,json,re,unicodedata
from itertools import combinations
import numpy as np
from evidence import series,FLAG,SKIP

def signals(data):
    initial=series(data)
    rows=[dict(位置=loc,观察=a,解释=b) for status,loc,a,b in initial if status in (FLAG,SKIP)]
    reader=csv.reader(io.StringIO(data.decode('utf-8-sig')))
    names=next(reader)
    arr=np.array(list(reader),float)
    n=len(arr)
    notes=[dict(范围=f'{n} 行，{len(names)} 列。按输入顺序分析。重复片段按含表头记录号报告。',限制='二阶差分反映高频变化，也会含有效信号。需核查同步采样、滤波、量化与公共输入。')]
    if n<40:
        notes.append(dict(跳过='不足 40 行，未检查差分与局部波动。'))
        return {'说明':notes,'数据复核':rows}
    active={}
    for name,x in zip(names,arr.T):
        scale=np.max(abs(x))
        if not scale:continue
        y=np.diff(x/scale,2)
        if y.std()<1e-12:
            notes.append(dict(跳过=name+' 的二阶差分变化不足'))
            continue
        active[name]=y
        w=max(12,len(y)//8)
        chunks=np.array_split(y,len(y)//w)
        levels=np.array([part.std() for part in chunks])
        low,high=levels.argmin(),levels.argmax()
        if levels[high]>8*max(levels[low],1e-12):
            starts=np.cumsum([0]+[len(p) for p in chunks])
            span=lambda j:f'记录 {starts[j]+2}–{starts[j+1]+3}'
            rows.append(dict(位置=name,观察='分段波动变化',证据=f'{span(low)} 与 {span(high)} 的二阶差分标准差相差超过 8 倍。',解释='核对量程、工作状态切换、缺失值填充与分段处理。'))
    for a,b in combinations(active,2):
        u,v=active[a],active[b]
        best=(0,0,0)
        for lag in range(-4,5):
            l=u[max(0,-lag):len(u)-max(0,lag)]
            r=v[max(0,lag):len(v)-max(0,-lag)]
            if min(l.std(),r.std())<1e-12:continue
            l=l-l.mean();r=r-r.mean()
            corr=float(np.sum(l*r)/np.sqrt(np.sum(l*l)*np.sum(r*r)))
            if abs(corr)>abs(best[0]):best=(corr,lag,len(l))
        if abs(best[0])>=.985:
            rows.append(dict(位置=a+' / '+b,观察='二阶差分高度相关',证据=f'r={best[0]:.6f}，后列相对前列滞后 {best[1]} 行，重叠 {best[2]} 个差分。',解释='在正负 4 行内选最大绝对相关。核查共同激励、派生通道与同步处理。'))
    if not rows:notes.append(dict(结果='未触发当前规则，不证明数据来源。'))
    return {'说明':notes,'数据复核':rows}

def norm(s):return re.sub(r'\s+',' ',unicodedata.normalize('NFKC',s).casefold()).strip()
def references(data):
    records=json.loads(data.decode('utf-8-sig'))
    if not isinstance(records,list):raise ValueError('需要 batch.py crossref 的 JSON 列表')
    rows=[]
    for obj in records:
        src=obj['input']
        doi=src['doi'].strip().lower()
        warnings=[]
        if obj.get('error') or not obj.get('title'):warnings.append('元数据未核实，检查 DOI、登记机构与访问状态')
        if obj.get('title_similarity',1)<.8:warnings.append('题名相似度低，核查版本或 DOI')
        if not src.get('title'):warnings.append('未提供原题名，未比对')
        for key,direction in [('updates','该文的更新通知'),('notice_for','本条是通知，关联原文')]:
            for event in obj.get(key,[]) or []:
                kind=event.get('type','').lower()
                label={'retraction':'撤稿','correction':'更正','erratum':'勘误','expression_of_concern':'关注声明','expression-of-concern':'关注声明'}.get(kind,kind or '未知')
                warnings.append(f'{direction} · {label} · {event.get("DOI","缺少编号")}')
        claim=norm(src.get('claim') or '')
        excerpt=norm(src.get('excerpt') or '')
        if claim and excerpt:
            numbers=lambda s:set(re.findall(r'(?<![\d.])[+−-]?\d+(?:\.\d+)?(?:e[+-]?\d+)?%?',s))
            diff=numbers(claim)-numbers(excerpt)
            if diff:warnings.append('所给摘录中未找到相同数字写法：'+'、'.join(sorted(diff))+'。先核对单位、舍入及引用位置')
            if claim in excerpt:warnings.append('摘录包含该表述，仍需核查上下文和适用范围')
            else:warnings.append('未确认逐字包含，需人工判断是否支持转述')
        else:warnings.append('缺少引文主张或原文摘录，未检查内容支持度')
        rows.append(dict(标识=doi,位置=src.get('location',''),登记题名=obj.get('title',''),复核='。'.join(warnings),来源=obj.get('source',''),查询时间=obj.get('time','')))
    return {'说明':[dict(范围='离线分析提供的登记记录与摘录。未列出更新不代表没有更正或撤稿，摘录不完整时不得判定虚构。')],'引用复核':rows}
