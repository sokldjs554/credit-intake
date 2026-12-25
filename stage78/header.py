"""Describe actual ink in the top rows, without reading file identifiers."""
import fitz
import numpy as np
import cv2

def describe(gray):
    # Suppress the border of a table before finding the first two text lines.
    b=(gray<180).astype(np.uint8)
    for kernel in ((1,90),(55,1)):
        b-=cv2.morphologyEx(b,cv2.MORPH_OPEN,np.ones(kernel,np.uint8))
    h,w=b.shape
    mask=(b.sum(1)>8).astype(np.uint8)[:,None]
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((4,1),np.uint8))
    spans=[(a,z) for a,z in np.flatnonzero(np.diff(np.r_[0,mask[:,0],0])).reshape(-1,2) if z-a>=7]
    result=[]
    for j in range(2):
        if j>=len(spans):
            result.extend([0.]*10)
            continue
        a,z=spans[j]
        ink=b[a:z]
        x=np.flatnonzero(ink.any(0))
        left,right=x[0]/w,(x[-1]+1)/w
        center=abs(left+right-1)
        gap=(spans[j+1][0] if j+1<len(spans) else h)-z
        result.extend([a/h,(z-a)/h,left,1-right,center,len(x)/w,
                       min(gap,75)/75,ink.mean(),ink[:,w//3:2*w//3].mean(),
                       float((z-a>=17) and center<.13 and left>.06)])
    return [round(float(v),5) for v in result]

def scan(pdf):
    values=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        for page in doc:
            w,h=page.rect.width,page.rect.height
            factor=min(800/w,1250/h)
            pix=page.get_pixmap(matrix=fitz.Matrix(factor,factor),colorspace=fitz.csGRAY,
                                clip=fitz.Rect(0,0,w,.22*h))
            gray=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
            values.append(describe(gray[:,pix.width//28:pix.width-pix.width//28]))
    return values
