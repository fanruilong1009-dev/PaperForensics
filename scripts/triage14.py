"""Deterministic visual routing and spatial comparison of V12 and V13."""
from pathlib import Path
import cv2 as cv,numpy as np
import re
import clone12,clone13

KINDS=[
 ('显微图',r'micrograph|microscop|\b(?:TEM|SEM|STEM|AFM)\b|显微|电镜','排除标尺、共享对照及相邻视野重叠。'),
 ('电路图',r'circuit|schematic|电路|原理图','核对位号、元件和连线，重复模块不能按复制处理。'),
 ('频谱图',r'spectr(?:um|a)|power spectral|频谱|光谱','确认频率轴、分辨带宽和归一化方式，排除仪器底噪。'),
 ('曲线图',r'curve|waveform|oscilloscope|曲线|波形','确认坐标和线宽，裁切绘图区后再做曲线复算。'),
 ('示意图',r'diagram|illustration|示意图|流程图','核对图例、重复符号和模板。'),
 ('天文图像',r'JWST|galax|telescope|星系|望远镜','比较滤镜、天区和曝光，排除同一底图。')]
DOMAINS=[
 ('通信电子',r'antenna|mmwave|channel measurement|wireless|circuit|通信|天线|电路','核对带宽、采样率、单位、仪器网格和公共信号源。'),
 ('材料',r'microscop|thin film|alloy|nanostructure|材料|薄膜|显微','核对倍率、标尺、取样区域、批次及对照。'),
 ('天文',r'JWST|galax|telescope|cosmic|星系|天文','核对天区、滤镜、曝光及同一观测的多种处理。')]
def domains(text):
    return [{'field':k,'check':s} for k,p,s in DOMAINS if re.search(p,text,re.I)] or [dict(field='通用',check='核对图注、单位和数据来源。')]

def classify(a,caption=''):
    h,w=a.shape[:2]
    s=min(1,650/max(w,h))
    g=cv.cvtColor(cv.resize(a,None,fx=s,fy=s),cv.COLOR_BGR2GRAY)
    edges=cv.Canny(g,60,150)
    horizontal=float(np.max((edges>0).mean(1)))
    vertical=float(np.max((edges>0).mean(0)))
    white=float((g>238).mean())
    tags=[(k,n) for k,p,n in KINDS if re.search(p,caption,re.I)]
    if tags:source='图注关键词'
    else:
        source='像素启发式'
        if max(horizontal,vertical)>.55 and min(horizontal,vertical)>.25:
            tags=[('坐标或网格','先排除坐标轴、网格、图例和面板边界。')]
        elif white>.68:
            tags=[('浅底线图或文字','检查重复标签和符号，需结合图注确认。')]
        elif g.std()>12 and (edges>0).mean()>.05:
            tags=[('纹理图','核对取景、标尺、底图和自然重复结构。')]
        else:tags=[('未定','不能仅靠像素判定图种，需核对原图。')]
    return dict(types=[k for k,_ in tags],checks=[n for _,n in tags],basis=source,
                white=round(white,3),axis=[round(horizontal,3),round(vertical,3)])

def compare(a,caption='',folder=None):
    route=classify(a,caption)
    left,view=clone12.detect(a)
    right,mask=clone13.detect(a)
    points=np.int32(left['points'])
    count=0
    if len(points):
        x,y,u,v=points.T
        count=int(np.count_nonzero((mask[y,x]>0)&(mask[v,u]>0)))
    both=left['status']=='candidate' and right['status']=='candidate'
    overlap=both and count>=4 and count>=.5*len(points)
    chart=any(k in route['types'] for k in ['坐标或网格','浅底线图或文字','电路图','示意图','频谱图','曲线图'])
    if overlap:state='先核图表元素' if chart else '位置重合'
    elif both:state='位置需核'
    elif left['points']:state='仅 V12'
    elif right['regions']:state='仅 V13'
    elif right['secondary']:state='次级候选'
    elif 'insufficient' in (left['status'],right['status']):state='特征不足'
    else:state='未提示'
    if folder:
        folder.mkdir(parents=True)
        for name,img in [('v12',view),('mask',mask),('original',a)]:
            (folder/(name+'.png')).write_bytes(cv.imencode('.png',img)[1].tobytes())
    return dict(state=state,route=route,v12=left['status'],v13=right['status'],pairs=len(points),
                covered=count,groups=len(right['regions']),secondary=len(right['secondary']),
                method=left['method'],locations=right['regions'],deferred=right['secondary'])
