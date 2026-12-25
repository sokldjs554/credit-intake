"""Reuse two isolated OCR handles and one raster per visual header."""
import ctypes as c
import re
from stage76.reader import Pool,cv2,read_title
from stage74.reader import fitz,np,slope,rotate,band,SKIP,needs_block
from stage79.vision import geometry,describe

def title(reader,crop,psm):
    if crop.ndim!=2 or crop.dtype!=np.uint8 or not 0<crop.size<=400000 or psm not in (6,11):
        raise ValueError('invalid title region')
    with reader.lock:
        if not reader.api:
            return read_title(crop,psm)
        x=cv2.resize(crop,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
        h,w=x.shape
        reader.mode(reader.api,psm)
        reader.image(reader.api,x.ctypes.data,w,h,1,x.strides[0])
        try:
            out=reader.read(reader.api)
            if not out:
                raise RuntimeError('title recognition failed')
            try:
                return re.sub(r'\s+','',c.string_at(out).decode('utf8'))
            finally:
                reader.free(out)
        finally:
            reader.clear(reader.api)
            reader.reset(reader.api)

def scan(pdf,reasons,pool):
    results=[(0.,'skipped',False,'','')]*len(reasons)
    counts=[0]*len(reasons)
    jobs=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        if len(doc)!=len(reasons):
            raise ValueError('wrong route count')
        for i,reason in enumerate(reasons):
            if reason in SKIP:
                continue
            page=doc[i]
            factor=min(960/page.rect.width,1600/page.rect.height)
            pix=page.get_pixmap(matrix=fitz.Matrix(factor,factor),colorspace=fitz.csGRAY)
            jobs.append((i,np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width),reason))
    def run(slot):
        reader=pool.readers[slot]
        for i,gray,reason in jobs[slot::2]:
            angle,mode=slope(gray)
            applied=.35<=abs(angle)<=5
            x=rotate(gray,angle) if applied else gray
            line=title(reader,band(x),6)
            more=needs_block(line,reason)
            block=title(reader,x[:240,35:-35],11) if more else ''
            results[i]=(angle,mode,applied,line,block)
            counts[i]=1+int(more)
    list(pool.workers.map(run,range(min(2,len(jobs)))))
    return results,counts

def measure(gray):
    border=gray.shape[1]//28
    angle,mode=slope(gray)
    use=.35<=abs(angle)<=5
    cropped=gray[:,border:gray.shape[1]-border]
    aligned=rotate(gray,angle)[:,border:gray.shape[1]-border] if use else cropped
    raw=geometry(cropped)
    ink=describe(cropped)
    return ink,dict(angle=angle,mode=mode,applied=use,raw=raw,
                    geom=geometry(aligned) if use else raw,ink=describe(aligned) if use else ink)

def headers(pdf,pool):
    pages=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        for p in doc:
            w,h=p.rect.width,p.rect.height
            f=min(800/w,1250/h)
            pix=p.get_pixmap(matrix=fitz.Matrix(f,f),colorspace=fitz.csGRAY,clip=fitz.Rect(0,0,w,.22*h))
            pages.append(np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width))
    return tuple(map(list,zip(*pool.workers.map(measure,pages))))
