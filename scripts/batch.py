"""Local PDF audit. Crossref calls require a separate, reviewed CSV."""
import csv,sys,re,json,hashlib,datetime,time,urllib.request,urllib.parse
from pathlib import Path
from itertools import combinations
from difflib import SequenceMatcher
from audit import main

def extract(folder,*files):
    import fitz
    root=Path(folder)
    root.mkdir(exist_ok=False)
    seen=set()
    items=[]
    refs={}
    log=[]
    for path in files:
        docid=hashlib.sha256(Path(path).read_bytes()).hexdigest()
        if docid in seen: continue
        seen.add(docid)
        unique=set()
        with fitz.open(path) as pdf:
            for page in pdf:
                label=f'{len(seen)} {Path(path).name} p{page.number+1}'
                for doi in re.findall(r'10\.\d{4,9}/[-._;()/:A-Z0-9]+',page.get_text(),re.I):
                    refs.setdefault(doi.lower().rstrip('.,;:'),label)
                for entry in page.get_images(full=True):
                    x,_,w,h=entry[:4]
                    if x in unique: continue
                    unique.add(x)
                    tag=label+f' xref{x}'
                    if min(w,h)<20 or w*h>20000000:
                        log.append([tag,'size skipped',w,h]);continue
                    try:
                        pix=fitz.Pixmap(pdf,x)
                        if not pix.colorspace: raise ValueError('mask')
                        if pix.colorspace.n!=3: pix=fitz.Pixmap(fitz.csRGB,pix)
                        name=f'd{len(seen)}-{x}.png'
                        pix.save(str(root/name))
                        items.append((docid,tag,name))
                        log.append([tag,name,w,h,docid])
                    except Exception as e: log.append([tag,str(e)])
    (root/'inventory.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8')
    with (root/'dois.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.writer(f)
        writer.writerow(['doi','location','title'])
        for doi,loc in refs.items(): writer.writerow([doi,loc,''])
    n=0
    with (root/'pairs.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.writer(f)
        writer.writerow(['id','kind','value','df','df2','op','p'])
        for a,b in combinations(items,2):
            if a[0]==b[0]: continue
            writer.writerow([a[1]+' / '+b[1],'image',a[2],b[2],'','',''])
            n+=1
    print(len(seen),'documents',len(items),'images',n,'pairs',len(refs),'possible DOIs')
    if 0<n<=60: main(root/'pairs.csv',str(root/'evidence'))
    else: print('No automatic comparison. Check inventory and split large manifests.')

def lookup(src,target):
    results=[]
    with open(src,encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            doi=row['doi'].strip().lower()
            record={'input':row,'time':datetime.datetime.now(datetime.timezone.utc).isoformat()}
            try:
                if not re.fullmatch(r'10\.\d{4,9}/[-._;()/:a-z0-9]+',doi): raise ValueError('DOI format')
                url='https://api.crossref.org/works/'+urllib.parse.quote(doi,safe='/')
                record['source']=url
                time.sleep(1)
                with urllib.request.urlopen(url,timeout=15) as res:
                    m=json.loads(res.read(5000000))['message']
                if m['DOI'].lower()!=doi: raise ValueError('different DOI')
                title=(m.get('title') or [''])[0]
                record.update(title=title,updates=m.get('updated-by',[]),notice_for=m.get('update-to',[]),
                              status='有更新，核对通知' if m.get('updated-by') else '未见更新记录，仍需核实')
                if title and row.get('title'):
                    norm=lambda t:re.sub(r'\W','',t.casefold())
                    record['title_similarity']=round(SequenceMatcher(None,norm(title),norm(row['title'])).ratio(),3)
            except Exception as e: record.update(status='未核实',error=str(e))
            results.append(record)
    Path(target).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__': {'pdf':extract,'crossref':lookup}[sys.argv[1]](*sys.argv[2:])
