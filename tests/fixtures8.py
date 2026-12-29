"""Regenerate original synthetic calibration fixtures."""
from pathlib import Path
import numpy as np
import cv2 as cv
import fitz
dst=Path(__file__).resolve().parents[1]/'examples'
def fixtures():
    a=np.full((320,800,3),28,np.uint8)
    for x in range(0,800,80):cv.line(a,(x,0),(x,319),(55,55,55))
    for y in range(0,320,40):cv.line(a,(0,y),(799,y),(55,55,55))
    x=np.arange(800)
    cv.polylines(a,[np.int32(np.c_[x,160-98*np.sin(x*2*np.pi/160)])],False,(70,235,245),3)
    cv.imwrite(str(dst/'scope.png'),a)
    b=np.random.default_rng(79).integers(40,216,(260,500),dtype=np.uint8)
    b=cv.GaussianBlur(b,(9,9),1.6)
    b[230:235,350:450]=255
    cv.imwrite(str(dst/'scale.png'),b)
    c=np.full((380,800),255,np.uint8)
    for pos,caption in [((50,95),'R1 = 10 kohm'),((50,220),'C1 = 100 nF')]:
        cv.putText(c,caption,pos,cv.FONT_HERSHEY_SIMPLEX,1.8,0,3,cv.LINE_AA)
    cv.imwrite(str(dst/'labels.png'),c)
    doc=fitz.open()
    page=doc.new_page()
    page.insert_text((50,60),'Synthetic engineering example / Not research data',fontsize=16)
    page.insert_text((50,110),'RC schematic: R1 = 10 kohm, C1 = 100 nF.\nOscilloscope: T = 2 ms, f = 750 Hz.\nXRD: 2theta = 60 deg, lambda = 0.154 nm, d = 0.154 nm.\nF(1, 23) = 8.58, p = 0.007',fontsize=12,lineheight=1.7)
    page.insert_image((50,245,530,437),filename=str(dst/'scope.png'))
    doc.save(dst/'sample8.pdf')
if __name__=='__main__':fixtures()
