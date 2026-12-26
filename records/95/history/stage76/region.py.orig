from stage72.reader import fitz,np,slope,rotate,cv2
from stage75.region import crop

def scan(pdf,baseline,reader):
    results=[]
    jobs=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        if len(doc)!=len(baseline['evidence']):
            raise ValueError('page count mismatch')
        for i,(p,e) in enumerate(zip(doc,baseline['evidence'],strict=True)):
            item=dict(kind='known',box=[],code='',calls=0)
            results.append(item)
            if e['number'] or e['conflict']:
                continue
            factor=min(960/p.rect.width,1600/p.rect.height)
            pix=p.get_pixmap(matrix=fitz.Matrix(factor,factor),colorspace=fitz.csGRAY)
            gray=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
            angle=e['angle']
            if baseline['ocr'] and e['mode']=='skipped':
                angle,_=slope(gray)
            if .35<=abs(angle)<=5:
                gray=rotate(gray,angle)
            kind,box,region=crop(gray)
            item.update(kind=kind,box=box)
            if region is None:
                continue
            # Avoid paying for easy body lines. Inverted badges always get a pass.
            if kind=='line' and i and not baseline['new'][i-1]['review'] and not baseline['topics'][i]['serial']:
                continue
            fallback=None
            if kind=='inverse':
                x,y,w,h=box
                g=cv2.normalize(255-gray[y+4:y+h-4,x+4:x+w-4],None,0,255,cv2.NORM_MINMAX)
                fallback=cv2.copyMakeBorder(g,10,10,12,12,cv2.BORDER_CONSTANT,value=255)
            jobs.append((i,region,fallback))
    for i,code,calls in reader.recognize(jobs):
        results[i].update(code=code,calls=calls)
    return results
