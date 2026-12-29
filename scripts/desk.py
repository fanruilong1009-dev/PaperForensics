import ast,base64,csv,io,json,math,re,statistics,sys
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
import fitz
from audit import test,compare
from verify import equations,replay

N=r'(?:\d+(?:\.\d+)?|\.\d+)'
pattern=re.compile(r'(?<!\w)([tFr])\s*\(\s*('+N+r')\s*(?:,\s*('+N+r'))?\s*\)\s*=\s*([-+]?'+N+r')\s*[,;]\s*[pP]\s*([=<>≤≥])\s*('+N+r')(?![\deE])')
sci=N+r'(?:[eE][-+]?\d{1,3})?'
extended=re.compile(r'(?<!\w)([tFrzZ]|χ²|χ2|chi2)\s*(?:\(\s*('+N+r')\s*(?:[,，]\s*('+N+r'))?\s*\))?\s*=\s*([-+]?'+sci+r')\s*[,;，；]\s*[pP]\s*(<=|>=|[=<>≤≥])\s*('+sci+r')(?![\w%×]|\s*[×*]|\.\d|,\d)')
def pdf(data,enhanced=True):
    parser=extended if enhanced else pattern
    out=[]
    with fitz.open(stream=data,filetype='pdf') as doc:
        for p in doc:
            s=p.get_text().replace('−','-').replace('\xad\n','')
            if not s.strip():out.append([p.number+1,'无文本层','需要 OCR'])
            for m in parser.finditer(s):
                k,d,e,x,op,y=m.groups()
                if enhanced:
                    k={'χ²':'chi2','χ2':'chi2','Z':'z'}.get(k,k)
                    op={'<=':'≤','>=':'≥'}.get(op,op)
                    if (k=='z')==bool(d):continue
                if (k=='F')!=bool(e):continue
                try:
                    st,msg=test(k,x,d,e or '',op,y)
                    if k=='z':st='双侧假设下'+st
                    if k=='t':
                        from scipy.stats import t
                        msg+=f'；较小单尾概率 {t.sf(abs(float(x)),float(d)):.6g}，须核对预设方向'
                        st='双侧假设下'+st
                    out.append([p.number+1,' '.join(m.group().split()),st+' · '+msg])
                except Exception as err:out.append([p.number+1,m.group(),'未核实 '+str(err)])
            for line in s.splitlines():
                if len(line)<150 and re.search(r'[A-Za-zΑ-ω][\w ()]{0,20}\s*=\s*[^=]',line) and not parser.search(line):
                    out.append([p.number+1,line.strip(),'候选等式 · 需核对上下标和单位'])
    return out

def table(data,code,col,metric,reported,tol):
    rd=csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
    if not rd.fieldnames or len(set(rd.fieldnames))!=len(rd.fieldnames) or col not in rd.fieldnames:raise ValueError('请检查列名和重复表头')
    vals=[]
    for row in rd:
        if None in row or None in row.values():raise ValueError('列数异常')
        z=float(row[col])
        if not math.isfinite(z):raise ValueError('存在非有限数')
        vals.append(z)
    if not vals or tol<0 or not all(map(math.isfinite,[reported,tol])):raise ValueError('请核对数值与容差')
    value={'mean':statistics.mean,'sum':math.fsum,'median':statistics.median,'std':statistics.stdev,'count':len}[metric](vals)
    out=[[col,f'{metric} · n={len(vals)} · 报告值 {reported} ± {tol}',f'复算 {value:.12g} · '+('相容' if abs(value-reported)<=tol or math.isclose(value,reported,rel_tol=1e-12) else '超出容差')]]
    if code:
        hits=0
        for n in ast.walk(ast.parse(code.decode('utf-8-sig'))):
            if not isinstance(n,ast.Call):continue
            name=ast.unparse(n.func)
            fun=name.split('.')[-1]
            if fun not in ('mean','sum','median','count','std','stdev','average','nanmean','pstdev'):continue
            src=ast.unparse(n)
            same=any(isinstance(v,ast.Constant) and v.value==col for v in ast.walk(n))
            info='同列名' if same else '列名待核'
            info+=' · '+('操作名对应' if fun==metric or (fun=='stdev' and metric=='std') else '操作名不同')
            if metric=='std':info+=' · 核对 ddof，复算为样本标准差'
            out.append([f'L{n.lineno}',src[:220],info+' · 仅静态线索'])
            hits+=1
        if not hits:out.append(['代码','未找到支持的汇总调用','未执行代码，不能判定一致'])
    return out

def inspect(q):
    data=[base64.b64decode(x,validate=True) for x in q['files']]
    mode=q['mode'];pic=''
    from evidence import bundle,TITLES
    if mode in TITLES:return bundle(mode,data)
    if mode in ('tech','pdf'):
        from auto import screen,tool
        return screen(data[0],pdf) if mode=='pdf' else tool(data[0],q['kind'],q.get('span',''))
    elif mode=='csv': rows=table(data[0],data[1] if len(data)>1 else None,q['col'],q['metric'],float(q['reported']),float(q['tol']))
    elif mode=='formula':rows=equations(q['formula'])
    elif mode=='replay':rows=replay(data[0],q['score'],float(q['claim']),float(q['margin']))
    elif mode=='image':
        from PIL import Image
        import numpy as np,cv2
        def load(raw):
            with Image.open(io.BytesIO(raw)) as im:
                if im.width*im.height>12000000:raise ValueError('请裁剪面板')
                return cv2.cvtColor(np.array(im.convert('RGB')),cv2.COLOR_RGB2BGR)
        from regions import classify
        a,b=map(load,data)
        state,pts,img,method=compare(a,b,enhanced=True)
        if pts:
            reason=classify(a,b,pts)
            if reason:method+=' · 另核图例或背景 '+reason
        rows=[[state,method,json.dumps(pts[:12])+' · 坐标最多展示 12 组']]
        if img is not None:pic=base64.b64encode(cv2.imencode('.png',img)[1]).decode()
    else:raise ValueError('mode')
    from evidence import report,INFO
    import hashlib
    labels={'pdf':'统计表达式与候选等式','csv':'列统计与代码线索','image':'图片匹配','formula':'代数恒等检查','replay':'预测复算'}
    res=dict(rows=rows,pic=pic)
    if 0<len(rows)<=400 and all(len(str(s))<1100 for row in rows for s in row):
        items=[[INFO,('页 ' if mode=='pdf' else '')+str(loc),str(src),str(result)] for loc,src,result in rows]
        items.extend([INFO,'输入 '+str(i+1),'SHA-256',hashlib.sha256(d).hexdigest()] for i,d in enumerate(data))
        items.append([INFO,'复核范围','默认假设需查原文','统计复算须核对单尾、双尾及校正。候选等式、匹配结果和静态调用均需对照原件。'])
        res['pdf']=base64.b64encode(report([(labels[mode],items,base64.b64decode(pic))])).decode()
    return res

class Local(BaseHTTPRequestHandler):
    def reply(self,body,mime):
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; frame-ancestors 'none'")
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        if self.path!='/':return self.send_error(404)
        self.reply(Path(__file__).with_name('desk.html').read_bytes(),'text/html')
    def do_POST(self):
        host='127.0.0.1:'+str(self.server.server_port)
        if self.path!='/review' or self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host:return self.send_error(403)
        try:
            size=int(self.headers['Content-Length'])
            if not 0<size<42000000:raise ValueError('文件总量须小于 30 MB')
            res=inspect(json.loads(self.rfile.read(size)))
        except Exception as err:res={'error':str(err) or '解析失败'}
        self.reply(json.dumps(res).encode(),'application/json')
if __name__=='__main__':
    server=HTTPServer(('127.0.0.1',int(sys.argv[1]) if len(sys.argv)>1 else 8765),Local)
    print('http://127.0.0.1:'+str(server.server_port),flush=True)
    server.serve_forever()
