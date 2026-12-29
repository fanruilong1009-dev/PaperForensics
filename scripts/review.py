"""Run isolated deterministic reviewers; no third-party model calls."""
import sys,json,math,subprocess,html
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from math import pi,log2,expm1,log
rules={
 'ber':('errors bits','ratio','errors / bits','实测硬判决误码率，核对比特数、编码阶段与估计方法'),
 'capacity':('hz snr_db','bit/s','B log2(1+10^(SNR_dB/10))','单路带限 AWGN 理论容量，核对多流与带宽定义'),
 'rc':('ohm farad','Hz','1/(2πRC)','理想单极点 RC，检查负载、寄生参数和角频率'),
 'power':('vrms ohm','W','Vrms²/R','纯电阻，检查峰值与有效值'),
 'stress':('force_n area_mm2','MPa','F/A','单轴工程应力，核对初始截面积与瞬时面积'),
 'density':('mass_g volume_cm3','g/cm³','m/V','核对孔隙、体积测量方式和单位'),
 'accuracy':('correct total','ratio','correct/total','单标签未加权准确率，检查宏平均与样本权重'),
 'f1':('tp fp fn','ratio','2TP/(2TP+FP+FN)','单一正类，检查宏微平均和零分母约定')}
def parse(r):
    k=r['kind'];keys=rules[k][0].split()
    if set(r['inputs'])!=set(keys): raise ValueError('参数名称不符')
    v=[r['inputs'][i] for i in keys]
    for name,x in zip(keys,v):
        if type(x) not in (int,float) or not math.isfinite(x): raise ValueError(name)
        if name in 'errors bits correct total tp fp fn'.split() and (type(x)!=int or x>2**53): raise ValueError('计数应为非负整数且不超过 2^53')
        if name!='snr_db' and (x<0 or (x==0 and name in 'bits total hz ohm farad area_mm2 volume_cm3'.split())): raise ValueError(name)
    if k in ('ber','accuracy') and v[0]>v[1]: raise ValueError('分子大于总数')
    if k=='f1' and sum(v)==0: raise ValueError('F1 分母为零')
    return k,v
def worker(role,r):
    k,v=parse(r)
    a,b=v[:2]
    if role=='forward':
        y={'ber':lambda:a/b,'accuracy':lambda:a/b,'capacity':lambda:a*math.log1p(10**(b/10))/log(2),
           'rc':lambda:1/(2*pi*a*b),'power':lambda:a*a/b,'stress':lambda:a/b,'density':lambda:a/b,
           'f1':lambda:2*a/(2*a+b+v[2])}[k]()
        if not math.isfinite(y): raise ValueError('超出数值范围')
        return y
    y,t=r['reported'],r['atol']
    if any(type(z) not in (int,float) or not math.isfinite(z) or z<0 for z in (y,t)): raise ValueError('结果或绝对容差错误')
    lo,hi=max(0,y-t),y+t
    if not math.isfinite(hi): raise ValueError('区间溢出')
    if role=='inverse':
        # Independent interval check via inverse equations
        factor,target=b,a
        if k=='f1': factor,target=2*a+b+v[2],2*a
        if k=='power': target=a**2
        if k=='capacity': factor,target=1,10**(b/10)
        if k=='rc': factor,target=math.tau*a*b,1
        def back(z): return expm1(z*log(2)/a) if k=='capacity' else factor*z
        left,right=back(lo),back(hi)
        if not all(map(math.isfinite,(left,right,target))): raise ValueError('inverse range')
        return (left<=target or math.isclose(left,target,rel_tol=1e-12)) and (target<=right or math.isclose(right,target,rel_tol=1e-12))
    variants={}
    if k in ('ber','accuracy'): variants['百分数']=100*a/b
    if k=='f1': variants['百分数']=200*a/(2*a+b+v[2])
    if k=='capacity' and b>=0: variants['输入为线性信噪比']=a*log2(1+b)
    if k=='rc': variants['角频率 rad/s']=1/(a*b)
    if k=='power': variants['正弦峰值']=a*a/(2*b)
    if k=='stress': variants['单位 Pa']=1e6*a/b
    if k=='density': variants['单位 kg/m³']=1000*a/b
    return {name:z for name,z in variants.items() if lo<=z<=hi}
def safe(role,r):
    try: return worker(role,r)
    except Exception as e: return {'error':str(e)}
def run(src,prefix):
    rows=json.loads(Path(src).read_text(encoding='utf8'))
    if not rows or len(set(r['id'] for r in rows))!=len(rows): raise ValueError('缺少记录或 ID 重复')
    def launch(role):
        data=[{k:r[k] for k in ('kind','inputs') if k in r} for r in rows] if role=='forward' else rows
        return json.loads(subprocess.check_output([sys.executable,__file__,role],input=json.dumps(data).encode()))
    with ThreadPoolExecutor(3) as pool: f,i,c=pool.map(launch,['forward','inverse','challenge'])
    report=[]
    for r,x,rev,alt in zip(rows,f,i,c):
        _,unit,formula,condition=rules.get(r.get('kind'),('','','',''))
        state='未核实'
        if isinstance(x,(int,float)) and type(rev)==bool and 'error' not in alt:
            ok=abs(x-r['reported'])<=r['atol'] or math.isclose(x,r['reported'],rel_tol=1e-12)
            state='复核分歧' if ok!=rev else '相容' if ok else '口径待核' if alt else '条件下冲突'
        report.append(dict(source=r,unit=unit,formula=formula,assumption=condition,forward=x,inverse_ok=rev,possible_alternatives=alt,status=state))
    Path(prefix+'.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    content='<meta charset="utf-8"><style>body{font:17px/1.65 sans-serif;max-width:900px;margin:4% auto;color:#153955}article{padding:14px;border-top:1px solid #abc}pre{white-space:pre-wrap}</style><h1>PaperForensics V5 · 工程复算</h1>三路规则计算共用转录输入。替代口径仅供排查，需核实原文。'
    for row in report:
        content+='<article><b>'+row['status']+'</b><pre>'+html.escape(json.dumps(row,ensure_ascii=False,indent=2))+'</pre></article>'
    Path(prefix+'.html').write_text(content,encoding='utf8')
if __name__=='__main__':
    if sys.argv[1]=='run': run(*sys.argv[2:])
    else: print(json.dumps([safe(sys.argv[1],r) for r in json.load(sys.stdin)],allow_nan=False))
