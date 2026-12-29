"""Offline extraction test on three public PLOS ONE papers. No PDFs bundled."""
from pathlib import Path
import sys,hashlib,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from desk import pdf
cases=[('0247416',10,'-2.707'),('0241351',5,'70.23'),('0010442',5,'.719')]
results=[]
for code,page,value in cases:
    data=(Path(sys.argv[1])/(code+'.pdf')).read_bytes()
    rows=[r for r in pdf(data) if 'p≈' in r[2]]
    if not any(r[0]==page and value in r[1] for r in rows):raise ValueError(code+' anchor missing')
    results.append(dict(doi='10.1371/journal.pone.'+code,sha256=hashlib.sha256(data).hexdigest(),rows=rows))
    print(code,len(rows),[r[:2] for r in rows if '冲突' in r[2]])
Path(sys.argv[2]).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
