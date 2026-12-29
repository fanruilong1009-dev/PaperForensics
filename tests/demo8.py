from pathlib import Path
import sys,json,fitz
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from auto import broken,excerpt,contact,engineering,technical,image,INFO,SKIP
from evidence import report
results=json.loads(Path(sys.argv[2]).read_text())
rows=[];failed=[];snips=[]
for r in results:
    ident=r['doi'][-7:]
    if r['found']:
        rows.append([INFO,'PLOS ONE '+ident,'F(1,23) = '+r['target'],f"原始提取命中，PDF 第 {r['found'][0][0]} 页。"])
        continue
    with fitz.open(Path(sys.argv[1])/(ident+'.pdf')) as doc:
        hits=[(p.number+1,excerpt(p,m.group()),m.group()) for p in doc for m in broken.finditer(p.get_text()) if r['target'] in m.group()]
        if hits:
            pg,part,src=hits[0]
            ref=f'R{len(snips)+1} p.{pg}'
            if part is not None:snips.append((ref,part))
            failed.append([SKIP,ref+'  PLOS ONE '+ident,'文字层：'+' '.join(src.split()),'首次未命中；上方为按阅读顺序排列的原页片段。'])
        else:failed.append([SKIP,ident,'未命中','查看原页。'])
summary=[[INFO,'测试设计','10 篇 PLOS ONE 论文，各预选一项 F(1,23)','选样限定于可检索到此类统计量的论文。命中指统计量、自由度与显著性表达式可以提取，不评价论文质量。'],
[INFO,'首次测试',f'{len(rows)} / {len(results)} 个核对点命中','以首次匹配为准，后加损坏符号提醒不计入命中。下列编号对应 DOI 10.1371/journal.pone. 加七位编号。']]
groups=[('公开论文  /  统计表达式提取',summary+rows,None),('回查  /  文本层与原页的差异',failed,contact(snips))]
ex=root/'examples'
a=engineering('RC schematic R1 = 10 kohm, C1 = 100 nF. T = 2 ms, f = 750 Hz. XRD 2theta = 60 deg, lambda = 0.154 nm, d = 0.154 nm','示例 p.1')
b,pic=technical(image((ex/'scope.png').read_bytes()),'scope',10)
groups.append(('合成演示  /  示波器、RC 与一级衍射',b+a,pic))
c,pic=technical(image((ex/'scale.png').read_bytes()),'scale',2)
groups.append(('合成演示  /  标尺标定',c+[[INFO,'适用范围','人工指定标尺为 2 微米','仅在图像等比例缩放且框选的是正确标尺时成立。标尺和波形示例为人工生成，无真实研究结论。']],pic))
Path(sys.argv[3]).write_bytes(report(groups))
