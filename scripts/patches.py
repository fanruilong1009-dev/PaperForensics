import cv2 as cv
import numpy as np

def search(a,b):
    # Coordinates in original panel pixels. Keep only strongest candidate.
    best=None
    def offer(t,target,x,y,w,h,rotation,threshold):
        nonlocal best
        if t.shape[0]>len(target) or t.shape[1]>target.shape[1] or t.std()<16: return
        _,score,_,(u,v)=cv.minMaxLoc(cv.matchTemplate(target,t,cv.TM_CCOEFF_NORMED))
        if score<threshold or (best and best[0]>=score): return
        H,W=t.shape
        patch=target[v:v+H,u:u+W]
        def high(z):
            return z.astype('float32')-cv.GaussianBlur(z,(7,7),1.3)
        if cv.matchTemplate(high(patch),high(t),cv.TM_CCORR_NORMED)[0,0] < (.54 if w==26 and h==26 else .78): return
        corners=[(0,0),(0,1),(1,1),(1,0)]
        pts=[[x+i*(w-1),y+j*(h-1),u+abs(rotation-i)*(W-1),v+abs(rotation-j)*(H-1)] for i,j in corners]
        best=score,pts
    if min(a.shape[:2]+b.shape[:2])<20: return None
    if a.shape[1]/len(a)>3 and b.shape[1]/len(b)>3:
        src,dst=[cv.cvtColor(m,cv.COLOR_BGR2GRAY) for m in (a,b)]
        y,x=round(len(src)*.12),round(src.shape[1]*.02)
        t=src[y:-y,x:-x]
        for s in np.arange(.5,1.56,.05):
            offer(cv.resize(t,None,fx=s,fy=s),dst,x,y,t.shape[1],len(t),0,.96)
    elif min(a.shape[:2]+b.shape[:2])>=32 and max(a.shape[:2]+b.shape[:2])<=384:
        channel=np.argmax(a.std((0,1))*b.std((0,1)))
        src,dst=[np.ascontiguousarray(m[:,:,channel]) for m in (a,b)]
        for y in range(0,len(src)-31,max(6,len(src)//20)):
            for x in range(0,src.shape[1]-31,max(6,src.shape[1]//24)):
                t=src[y:y+32,x:x+32]
                if t.std()<40 or (t>t.mean()).sum()<200: continue
                if min(t[i:i+16,j:j+16].std() for i in (0,16) for j in (0,16))<.5*t.std(): continue
                for k in (0,1):
                    offer(t if not k else cv.flip(t,-1),dst,x,y,32,32,k,.94)
        if best is None and max(a.shape[:2]+b.shape[:2])<=256:
            for y in range(0,len(src)-25,7):
                for x in range(0,src.shape[1]-25,7):
                    t=src[y:y+26,x:x+26]
                    if t.std()<10: continue
                    offer(t,dst,x,y,26,26,0,.989)
    return best
