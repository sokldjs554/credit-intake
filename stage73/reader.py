"""Run only the requested title crops. A failed read cannot produce a decision."""
from concurrent.futures import ThreadPoolExecutor
from stage72.reader import fitz,np,slope,rotate,band,read_title
from stage72.policy import number
from .policy import SKIP
import re

def read(item):
    i,gray,check_back=item
    angle,mode=slope(gray)
    applied=.35<=abs(angle)<=5
    x=rotate(gray,angle) if applied else gray
    line=read_title(band(x),6)
    more=check_back or not number(line) and len(re.findall('[가-힣]',line))<9
    block=read_title(x[:240,35:-35],11) if more else ''
    return i,(angle,mode,applied,line,block),more

def scan(pdf,reasons):
    results=[(0.,'skipped',False,'','')]*len(reasons)
    counts=[0]*len(reasons)
    indices=[i for i,k in enumerate(reasons) if k not in SKIP]
    if not indices:
        return results,counts
    pages=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        if len(doc)!=len(reasons):
            raise ValueError('wrong route count')
        for i in indices:
            page=doc[i]
            factor=min(960/page.rect.width,1600/page.rect.height)
            pix=page.get_pixmap(matrix=fitz.Matrix(factor,factor),colorspace=fitz.csGRAY)
            pages.append((i,np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width),reasons[i]=='reverse_check'))
    with ThreadPoolExecutor(3) as pool:
        for i,values,more in pool.map(read,pages):
            results[i]=values
            counts[i]=1+int(more)
    return results,counts
