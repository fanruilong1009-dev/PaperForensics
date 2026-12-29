"""Offline V9 benchmark. Score PDFs independently, then join by file hash."""
import argparse,hashlib,json,re,sys
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

def score(path,enhanced=False):
    from auto import screen
    from desk import pdf
    import cv2
    cv2.setNumThreads(1)
    data=Path(path).read_bytes()
    rows=screen(data,lambda d:pdf(d,enhanced=enhanced),enhanced=enhanced)['rows']
    return dict(sha=hashlib.sha256(data).hexdigest(),summary=rows[:3],
        flags=[x for x in rows if '· 待复核 ·' in x[0]],skips=sum('· 材料不足 ·' in x[0] for x in rows))

def decode(s):
    text=s['summary']
    n=[int(x) for x in re.findall(r'\d+',text[0][1])]
    eligible,images,pairs=map(int,re.findall(r'\d+',text[1][1]))
    total=int(re.search(r'结果 (\d+) 项',text[2][2])[1])
    if total>300:raise ValueError('truncated report: exclude or adjudicate before scoring')
    flags=[]
    for loc,src,msg in s['flags']:
        event='image' if 'xref' in loc else 'stat' if 'p≈' in msg else 'other'
        flags.append(dict(kind=event,location=loc.split(' · ',2)[-1],evidence=src[:160],explanation=msg[:260]))
    return dict(pages=n[0],missing_text_pages=n[1],statistics=n[2],eligible=eligible,images=images,pairs=pairs,insufficient=s['skips'],flags=flags)

def classify(record):
    v=record['observed']
    return set(f['kind'] for f in v['flags'])
def paired(record):
    target=record.get('target')
    if not target:return None
    key={x[2] for x in target}
    return any(set(map(int,re.findall(r'xref (\d+)',f['location'])))==key for f in record['observed']['flags'] if f['kind']=='image')
def summarize(group):
    counts=Counter()
    for r in group:
        v=r['observed'];k=classify(r)
        counts['n']+=1
        counts['alert']+=bool(k)
        counts['image_eligible']+=v['pairs']>0
        counts['stat_eligible']+=v['statistics']>0
        counts['insufficient']+=v['insufficient']>0
        counts['neither']+=not (v['pairs'] or v['statistics'])
        counts['candidates']+=len(v['flags'])
        counts['target_n']+=bool(r.get('target'))
        counts['target_hits']+=bool(paired(r))
        for key in ('stat','image','other'):counts[key]+=key in k
        for key in ('pages','pairs','statistics','missing_text_pages'):counts[key]+=v[key]
    return dict(counts)
def aggregate(rows):
    if not rows or len({r['doi'] for r in rows})!=len(rows) or len({r['sha'] for r in rows})!=len(rows):
        raise ValueError('empty or duplicate paper')
    return {key:summarize([r for r in rows if key=='all' or r['group']==key]) for key in ['all']+sorted({r['group'] for r in rows})}
def compare(manifest,folder):
    saved={x.stem:json.loads(x.read_text(encoding='utf8')) for x in Path(folder).glob('*.json') if re.fullmatch('[0-9a-f]{64}',x.stem)}
    rows=[];missing=[];diff=[]
    for r in manifest:
        sha=r['sha']
        if sha not in saved:missing.append(r['doi']);continue
        if saved[sha]['sha']!=sha:raise ValueError('hash mismatch')
        observed=decode(saved[sha])
        if observed!=r['observed']:diff.append(r['doi'])
        rows.append(dict(r,observed=observed))
    return dict(missing=missing,changed=diff,matched=len(rows),summary=aggregate(rows) if rows else {})
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['score','join','summary'])
    ap.add_argument('folder',nargs='?')
    ap.add_argument('--manifest',default=Path(__file__).resolve().parents[1]/'benchmark'/'papers.json')
    ap.add_argument('--results',default='outputs')
    ap.add_argument('--jobs',type=int,default=1)
    ap.add_argument('--v10',action='store_true',help='score with enhanced triage in a new results directory')
    args=ap.parse_args()
    if args.v10 and args.action!='score':ap.error('--v10 applies to score only')
    if args.action=='score':
        if not args.folder:ap.error('specify a local PDF directory')
        dest=Path(args.results)
        if args.v10 and dest.exists():ap.error('choose a new V10 results directory')
        dest.mkdir(parents=True,exist_ok=True)
        paths=sorted(Path(args.folder).glob('*.pdf'))
        if not paths:ap.error('no PDF files')
        failed=0
        with ProcessPoolExecutor(max_workers=args.jobs) as workers:
            for p,f in [(p,workers.submit(score,p,args.v10)) for p in paths]:
                try:
                    v=f.result()
                    if args.v10:v['detector']='V10'
                    (dest/(v['sha']+'.json')).write_text(json.dumps(v,ensure_ascii=False),encoding='utf8')
                except Exception as exc:
                    failed+=1;print(p.name,str(exc),file=sys.stderr)
        print('completed',len(paths)-failed,'failed',failed)
        return int(bool(failed))
    rows=json.loads(Path(args.manifest).read_text(encoding='utf8'))
    if args.action=='join':
        output=compare(rows,args.results)
        print(json.dumps(output,indent=2))
        return int(bool(output['missing'] or output['changed']))
    print(json.dumps(aggregate(rows),indent=2))
if __name__=='__main__':sys.exit(main())
