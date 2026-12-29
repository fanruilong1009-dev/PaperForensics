import sys,csv,math,statistics as st,hashlib
from decimal import Decimal

def check_t(df,t,p):
    from scipy.stats import t as dist
    d=float(df)
    x,y=map(Decimal,(t,p))
    if not (math.isfinite(d) and d>0 and x.is_finite() and y.is_finite() and 0<=y<=1):
        raise ValueError("invalid input")
    def half(v):
        return float(Decimal(1).scaleb(v.as_tuple().exponent))/2
    a,b=abs(float(x)),float(y)
    def prob(z):
        return 2*dist.sf(z,d)
    lo,hi=prob(a+half(x)),prob(max(0,a-half(x)))
    print("p",float(prob(a)),"range",float(lo),float(hi),
          "inconsistent" if lo>b+half(y)+1e-14 or hi<b-half(y)-1e-14 else "compatible")

def table(path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        rows=csv.reader(f)
        names=next(rows)
        if not names or len(set(names))!=len(names): raise ValueError("header")
        cols=[[] for _ in names]
        count=0; seen={}
        for i,row in enumerate(rows,2):
            count+=1
            if len(row)!=len(names): raise ValueError(i)
            first=seen.setdefault(tuple(row),i)
            if first!=i: print("repeat",first,i)
            for c,v in zip(cols,row):
                try: z=float(v)
                except ValueError: continue
                if math.isfinite(z): c.append(z)
        for name,c in zip(names,cols):
            print(repr(name),"numeric n",len(c),"total",count,
                  "mean",st.mean(c) if c else None,"sample SD",st.stdev(c) if len(c)>1 else None)

def images(*paths):
    from PIL import Image
    if len(paths)<2: raise ValueError("need two panels")
    def key(im):
        return im.size,hashlib.sha256(im.tobytes()).digest()
    seen={}
    for path in paths:
        with Image.open(path) as src:
            im=src.convert("RGBA")
        for op in [None,*Image.Transpose]:
            k=key(im if op is None else im.transpose(op))
            if k in seen:
                print("match",repr(seen[k]),repr(path),op.name if op is not None else "identity")
                break
        seen[key(im)]=path
    print("checked",len(paths))

if __name__=="__main__":
    {"t":check_t,"csv":table,"images":images}[sys.argv[1]](*sys.argv[2:])
