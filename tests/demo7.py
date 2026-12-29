from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
from evidence import run,TITLES,INFO,report
groups=[]
for mode,names in [('units',['units.txt']),('series',['signals.csv']),('graph',['network.json']),('curves',['curve0.png','curve1.png'])]:
    rows,pic=run(mode,[(root/'examples'/n).read_bytes() for n in names])
    if mode=='curves':rows.append([INFO,'示例说明','上方两张输入图，下方为提取曲线','右图人为平移曲线并加入灰度边界。检测器只标注几何相似与强边界，不认定拼接。'])
    groups.append(('合成演示  /  '+TITLES[mode],rows,pic))
Path(sys.argv[1]).write_bytes(report(groups))
