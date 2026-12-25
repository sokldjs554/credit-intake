"""Measure line geometry before/after local deskew. Never use filenames or test conditions."""
import cv2
import fitz
import numpy as np
from stage72.reader import slope,rotate
from stage78.header import describe

def geometry(gray):
    # Connected components remove box outlines without merging letters with the border.
    _,_,stats,_=cv2.connectedComponentsWithStats((gray<170).astype('uint8'))
    h,w=gray.shape
    x,y,a,b,_=stats[1:].T
    use=(a>=2)&(a<w*.19)&(b>=7)&(b<=54)
    x,y,a,b=[v[use] for v in (x,y,a,b)]
    if len(x)<3:
        return [0.]*9
    cy=y+b/2
    for pivot in sorted(set(cy)):
        line=np.abs(cy-pivot)<=8
        if line.sum()<3 or np.ptp(x[line])<30:
            continue
        left=x[line].min()
        right=(x+a)[line].max()
        top=y[line].min()
        bottom=(y+b)[line].max()
        other=y[y>bottom]
        gap=min(60,other.min()-bottom if other.size else h-bottom)
        return [round(float(t),5) for t in (top/h,(bottom-top)/h,left/w,1-right/w,
            abs((left+right)/w-1),np.percentile(b[line],85)/40,gap/60,
            min(1,line.sum()/40),min(1,len(x)/180))]
    return [0.]*9

def scan(pdf):
    out=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        for p in doc:
            w,h=p.rect.width,p.rect.height
            f=min(800/w,1250/h)
            pix=p.get_pixmap(matrix=fitz.Matrix(f,f),colorspace=fitz.csGRAY,clip=fitz.Rect(0,0,w,.22*h))
            gray=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
            border=pix.width//28
            angle,mode=slope(gray)
            use=.35<=abs(angle)<=5
            cropped=gray[:,border:pix.width-border]
            aligned=rotate(gray,angle)[:,border:pix.width-border] if use else cropped
            raw=geometry(cropped)
            out.append(dict(angle=angle,mode=mode,applied=use,raw=raw,
                            geom=geometry(aligned) if use else raw,ink=describe(aligned)))
    return out
