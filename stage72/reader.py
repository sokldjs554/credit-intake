"""Read the top band again from pixels. No condition, packet ID or answer key."""
import re, os
import subprocess
from concurrent.futures import ThreadPoolExecutor
import fitz
import numpy as np
import cv2

def slope(gray):
    # Restrict line orientations, not the page's orientation metadata.
    h,w=gray.shape
    lines=cv2.HoughLinesP(cv2.Canny(gray,55,155),1,np.pi/720,65,
                           minLineLength=w*.28,maxLineGap=10)
    a=[]
    for x,y,u,v in (() if lines is None else lines.reshape(-1,4).astype(float)):
        if u-x>w*.25 and abs(v-y)<.11*(u-x):
            a.append(np.degrees(np.arctan2(v-y,u-x)))
    if len(a)>=3:
        med=np.median(a)
        if np.median(np.abs(a-med))<.35:
            return round(float(med),2),'lines'
    # Text-only fallback. Compare projection sharpness over the same inner area.
    im=cv2.resize(255-gray,(480,max(1,h//2)),interpolation=cv2.INTER_AREA)
    def contrast(x):
        proj=rotate(im,x,0)[:,24:-24].mean(1)
        return float(np.var(proj))
    sc,ang=max((contrast(d/4),d/4) for d in range(-16,17))
    return (ang,'text') if sc>1.12*contrast(0) else (0.,'weak')

def rotate(im,angle,bg=255):
    h,w=im.shape
    return cv2.warpAffine(im,cv2.getRotationMatrix2D((w/2,h/2),angle,1),(w,h),
                          flags=cv2.INTER_CUBIC,borderValue=bg)

def band(im):
    # Trim side noise and isolate the first sizeable text row, ignoring box rules.
    width=im.shape[1]
    crop=im[:min(len(im),260),width//28:-width//28]
    b=(crop<155).astype(np.uint8)
    b-=cv2.morphologyEx(b,cv2.MORPH_OPEN,np.ones((1,95),np.uint8))
    mask=(b.sum(1)>=14).astype(np.uint8)[:,None]
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((5,1),np.uint8))
    spans=np.flatnonzero(np.diff(np.r_[0,mask[:,0],0])).reshape(-1,2)
    for y,end in spans:
        if 13<=end-y<=62:
            return crop[max(0,y-10):end+10]
    return crop[:108]

def read_title(im,psm):
    x=cv2.resize(im,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
    raw=subprocess.run(['tesseract','stdin','stdout','-l','kor+eng','--psm',str(psm)],
        input=cv2.imencode('.png',x)[1].tobytes(),capture_output=True,env=dict(os.environ,OMP_THREAD_LIMIT="1"),check=True,timeout=20)
    return re.sub(r'\s+','',raw.stdout.decode('utf8'))

def reread(gray):
    angle,mode=slope(gray)
    applied=.35<=abs(angle)<=5
    x=rotate(gray,angle) if applied else gray
    return angle,mode,applied,read_title(band(x),6),read_title(x[:240,35:-35],11)

def scan(pdf):
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        pages=[]
        for page in doc:
            factor=min(960/page.rect.width,1600/page.rect.height)
            pix=page.get_pixmap(matrix=fitz.Matrix(factor,factor),colorspace=fitz.csGRAY)
            pages.append(np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width))
    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(reread,pages))
