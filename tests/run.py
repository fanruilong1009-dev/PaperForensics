import subprocess,sys,hashlib,json,shutil,tempfile
from pathlib import Path
import cv2 as cv
import numpy as np
here=Path(__file__).resolve().parent
pdf=Path(sys.argv[1]).resolve()
if hashlib.sha256(pdf.read_bytes()).hexdigest()!='5c695fc70e03a17ae0c0ee4edf3e03247dde2915f7d79d3096df5d6bcc823698':
    raise ValueError('Check BioFors PDF version and panel order')
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    subprocess.run(['pdfimages','-png','-l','5',str(pdf),'im'],cwd=root,check=True)
    shutil.copy(here/'cases.csv',root)
    rng=np.random.default_rng(113)
    def texture():
        return cv.GaussianBlur(rng.integers(0,256,(400,400),dtype=np.uint8),(7,7),1.5)
    a=texture()
    cv.imwrite(str(root/'base.png'),a)
    for k,im in enumerate((a[60:315,50:360],cv.flip(a,1),cv.resize(a,(320,320)),cv.rotate(a,0),cv.convertScaleAbs(a,alpha=.8,beta=25),texture())):
        cv.imwrite(str(root/f'{k}.png'),im)
        with (root/'cases.csv').open('a',encoding='utf8') as f:
            print(f'synthetic image {k},image,base.png,{k}.png,,,,'+('待核' if k<5 else '未达阈值'),file=f)
    subprocess.run([sys.executable,str(here.parent/'scripts/audit.py'),str(root/'cases.csv'),sys.argv[2]],check=True)
    rows=json.loads(Path(sys.argv[2]+'.json').read_text(encoding='utf8'))
    for i in rows:
        if i['expected']!=i['status']: print('Mismatch',i['id'],i['status'])
    print('Matched expectations',sum(i['expected']==i['status'] for i in rows),'/',len(rows))
    if len(rows)!=28 or any(i['status']=='未核实' for i in rows): sys.exit(1)
    points=next(r for r in rows if r['id']=='BioFors Fig3b').get('xyXY',[])
    if not points or not all(31<=x<=76 and 44<=y<=86 and 43<=u<=85 and 52<=v<=91 for x,y,u,v in points):
        raise SystemExit('Fig3b: check annotated red regions')
    if any(r['expected']!=r['status'] for r in rows): raise SystemExit(1)
    print('Fig3b red region checked; second region not evaluated')
