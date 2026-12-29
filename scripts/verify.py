"""Bounded scalar rational identities and independent prediction replay."""
import ast,csv,hashlib,io,math,random,re
from collections import Counter
from fractions import Fraction as Q

ONE={():Q(1)}
def add(a,b,sign=1):
    out=a.copy()
    for mon,c in b.items():
        out[mon]=out.get(mon,0)+sign*c
    return {m:c for m,c in out.items() if c}

def mul(a,b):
    if len(a)*len(b)>16000: raise ValueError('多项式过大')
    out={}
    for m,c in a.items():
        for n,d in b.items():
            if len(m)+len(n)>32: raise ValueError('总次数超过 32')
            key=tuple(sorted(m+n))
            out[key]=out.get(key,0)+c*d
            if len(out)>500 or max(out[key].numerator.bit_length(),out[key].denominator.bit_length())>2048:
                raise ValueError('超出计算上限')
    return {m:c for m,c in out.items() if c}

def scalar(poly,env):
    return sum((c*math.prod(env[k] for k in m) for m,c in poly.items()),Q(0))

def identity(line):
    line=line.replace('−','-').replace('×','*').replace('^','**')
    if len(line)>240 or line.count('=')!=1 or not re.fullmatch(r'[a-zA-Z0-9_ .()+*/=\-]+',line):
        raise ValueError('限单个等号、显式乘法和英文变量名')
    restrictions=[];guards=[];names=set()
    def walk(t):
        if isinstance(t,ast.Name):
            names.add(t.id)
            return {(t.id,):Q(1)},ONE
        if isinstance(t,ast.Constant) and type(t.value) in (float,int):
            raw=ast.get_source_segment(expr,t)
            if not re.fullmatch(r'(?:\d+(?:\.\d*)?|\.\d+)',raw) or len(raw)>24:raise ValueError('仅支持普通十进制数字')
            v=Q(raw)
            return ({():v} if v else {}),ONE
        if isinstance(t,ast.UnaryOp) and isinstance(t.op,(ast.UAdd,ast.USub)):
            a,b=walk(t.operand)
            return (add({},a,-1) if isinstance(t.op,ast.USub) else a),b
        if not isinstance(t,ast.BinOp):raise ValueError('不支持函数、下标或其他语法')
        a,b=walk(t.left)
        if isinstance(t.op,ast.Pow):
            if not isinstance(t.right,ast.Constant) or type(t.right.value)!=int or not 1<=t.right.value<=8:raise ValueError('仅支持 1 至 8 次整数幂')
            u,v=ONE,ONE
            for _ in range(t.right.value): u,v=mul(u,a),mul(v,b)
            return u,v
        c,d=walk(t.right)
        if isinstance(t.op,ast.Div):
            if not c: raise ValueError('分母恒为零')
            guards.append(c)
            if any(c): restrictions.append('('+ast.unparse(t.right)+') ≠ 0')
            return mul(a,d),mul(b,c)
        if isinstance(t.op,ast.Mult):return mul(a,c),mul(b,d)
        if isinstance(t.op,(ast.Add,ast.Sub)):return add(mul(a,d),mul(b,c),1 if isinstance(t.op,ast.Add) else -1),mul(b,d)
        raise ValueError('不支持该运算')
    sides=[]
    for expr in map(str.strip,line.split('=')):
        tree=ast.parse(expr,mode='eval')
        if sum(1 for _ in ast.walk(tree))>100: raise ValueError('表达式过长')
        sides.append(walk(tree.body))
    (a,b),(c,d)=sides
    diff=add(mul(a,d),mul(c,b),-1)
    domain='；'.join(dict.fromkeys(restrictions)) or '实数标量'
    if not diff:return '恒等 · 共同定义域内交叉相乘差为 0 ｜ '+domain
    rng=random.Random(190)
    for i in range(40):
        env={k:(i+1 if i<2 else rng.randint(1,13)) for k in sorted(names)}
        den1,den2=scalar(b,env),scalar(d,env)
        if den1 and den2 and all(scalar(g,env) for g in guards) and scalar(diff,env):
            vals=', '.join(f'{k}={v}' for k,v in env.items())
            return f'非恒等 · {vals} 时左侧 {scalar(a,env)/den1}，右侧 {scalar(c,env)/den2} ｜ {domain}'
    return '非恒等 · 交叉相乘差多项式非零 ｜ '+domain

def equations(text):
    if len(text)>12000:raise ValueError('请分批核查')
    out=[]
    for n,line in enumerate(text.splitlines(),1):
        if not line.strip():continue
        try: status=identity(line)
        except (ValueError,SyntaxError,RecursionError,ZeroDivisionError) as e:status='未核实 · '+str(e)
        out.append([f'L{n}',line,status])
        if len(out)>40:raise ValueError('每批最多 40 条')
    if not out: raise ValueError('请输入等式')
    return out

def replay(data,metric,reported,tol):
    if metric not in ('accuracy','precision','recall','f1','mae','rmse'):raise ValueError('未知指标')
    if not all(map(math.isfinite,(reported,tol))) or tol<0:raise ValueError('核对报告值与容差')
    rows=csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
    fields=rows.fieldnames or []
    if len(fields)!=len(set(fields)) or not {'actual','predicted'}<=set(fields):raise ValueError('须含 actual 和 predicted，列名不可重复')
    classification=metric not in ('mae','rmse')
    ids={'train':set(),'test':set()}
    counts=Counter();duplicate=0;errors=[];cells=Counter()
    for n,r in enumerate(rows,2):
        if None in r or None in r.values():raise ValueError(f'记录 {n} 列数错误')
        split=r.get('split','test').strip()
        if split not in ids:raise ValueError(f'记录 {n} 的 split 须为 train 或 test')
        counts[split]+=1
        if 'sample_id' in r:
            key=r['sample_id'].strip()
            if not key:raise ValueError(f'记录 {n} 缺 ID')
            if key in ids[split] and split=='test':duplicate+=1
            ids[split].add(key)
        if split=='train':continue
        a,b=float(r['actual']),float(r['predicted'])
        if not all(map(math.isfinite,(a,b,a-b))):raise ValueError(f'记录 {n} 无效')
        if classification:
            if a not in (0,1) or b not in (0,1):raise ValueError('分类仅支持 0/1 标签，不自动阈值化')
            cells[int(a),int(b)]+=1
        else: errors.append(abs(a-b))
    n=counts['test']
    if not n: raise ValueError('没有测试记录')
    overlap=len(ids['train'] & ids['test'])
    note=f'训练与测试共有 {overlap} 个 ID' if 'sample_id' in fields and counts['train'] else '未检查训练与测试 ID 交集'
    if 'sample_id' in fields: note+=f'；测试重复记录 {duplicate} 条（按 ID）'
    if duplicate or overlap:note+='；须核实独立性，仍按原行计数'
    out=[['样本',f"训练 {counts['train']} · 测试 {n}",note]]
    if classification:
        tp,tn,fp,fn=[cells[k] for k in [(1,1),(0,0),(0,1),(1,0)]]
        out.append(['正类 1',f'TP={tp} TN={tn} FP={fp} FN={fn}','按行等权计算，比例范围 0–1'])
        def div(a,b):return a/b if b else None
        values=dict(accuracy=div(tp+tn,n),precision=div(tp,tp+fp),recall=div(tp,tp+fn),f1=div(2*tp,2*tp+fp+fn))
    else:
        peak=max(errors)
        values=dict(mae=math.fsum(e/n for e in errors),rmse=peak*math.sqrt(math.fsum((e/peak)**2 for e in errors)/n) if peak else 0)
    for name,val in values.items():
        msg='未定义 · 分母为零' if val is None else f'{val:.12g}'
        if name==metric and val is not None:
            ok=abs(val-reported)<=tol or math.isclose(val,reported,rel_tol=1e-12)
            msg+=' · '+('相容' if ok else '超出容差')
        out.append([name,f'报告值 {reported} ± {tol}' if name==metric else '补充指标',msg])
    out.append(['输入','SHA-256',hashlib.sha256(data).hexdigest()])
    return out
