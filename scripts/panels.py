"""Offline handoff for independent model or human review. No network."""
import json,sys
from pathlib import Path
def read(p): return json.loads(Path(p).read_text(encoding='utf8'))
def write(p,v):
    with Path(p).open('x',encoding='utf8') as f: json.dump(v,f,ensure_ascii=False,indent=2)
def setup(src,dest):
    dst=Path(dest);dst.mkdir()
    rows=read(src)
    if not rows or len({r['id'] for r in rows})!=len(rows): raise ValueError('IDs')
    for role,prompt in [('A','从原件独立提取参数，写出假设、公式、复算值和定位。'),('B','独立用逆算、边界或原始数据检验主张。不要读取 A 的输出。')]:
        write(dst/(role+'.json'),dict(task=prompt+'按 id 返回数组，每行含 id、verdict（相容/冲突/不足）、evidence（带页码的证据）。',claims=rows))
def collect(src,a,b,dest):
    rows=read(src)
    def checked(file):
        data=read(file)
        idx={r['id']:r for r in data}
        if len(idx)!=len(data) or set(idx)!={r['id'] for r in rows}: raise ValueError('coverage')
        for r in data:
            if r['verdict'] not in ('相容','冲突','不足') or not r['evidence'].strip(): raise ValueError('missing evidence')
        return idx
    x,y=checked(a),checked(b)
    write(dest,dict(task='反方逐项复查原件，优先查分歧。检验单位、舍入、对照复用和其他合理解释，给出反证位置及仍缺材料。不得推测动机。',cases=[
        dict(claim=r,A=x[r['id']],B=y[r['id']],disagreement=x[r['id']]['verdict']!=y[r['id']]['verdict']) for r in rows]))
if __name__=='__main__': {'setup':setup,'collect':collect}[sys.argv[1]](*sys.argv[2:])
