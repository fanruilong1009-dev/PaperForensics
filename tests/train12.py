"""Optional training only, uses synthetic texture pairs."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from clone12 import features,cv,np
from sklearn.neural_network import MLPClassifier
def train():
    rng=np.random.default_rng(112)
    samples=[]
    for k in range(4800):
        n=int(rng.choice([14,20,32]))
        def texture():
            return cv.GaussianBlur(rng.normal(size=(n,n)).astype('f'),(0,0),rng.uniform(.4,1.6))
        base=cv.resize(rng.normal(size=(4,4)).astype('f'),(n,n),interpolation=cv.INTER_CUBIC)
        a=base+texture()
        b=a+rng.uniform(.01,.6)*texture() if k%2 else base+texture()
        if k%4==0:b[:n//2]=a[:n//2]
        samples.append(features(a,b))
    clf=MLPClassifier(hidden_layer_sizes=(16,8,4),random_state=112,max_iter=260,early_stopping=True).fit(samples,np.arange(len(samples))%2)
    return [[w.tolist(),b.tolist()] for w,b in zip(clf.coefs_,clf.intercepts_)]
if __name__=='__main__':Path(sys.argv[1]).write_text(json.dumps(train()))
