from concurrent.futures import ThreadPoolExecutor
import cv2
from stage72.reader import fitz,np,slope,rotate,read_title
from .label import parse

def crop(gray):
    # Geometry in a 960 px-wide reference rendering.
    h,w=gray.shape
    roi=gray[:min(225,h//4),:w//2]
    shadow=(roi<145).astype(np.uint8)
    contours=cv2.findContours(shadow,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    for x,y,b,d in sorted(map(cv2.boundingRect,contours),key=lambda z:(z[1],z[0])):
        if not (20<=x<=220 and 50<=b<=245 and 20<=d<=75 and 1.6<b/d<7):
            continue
        cell=roi[y:y+d,x:x+b]
        if (cell<145).mean()>.51 and (cell>165).mean()>.018:
            inner=cell[4:-4,4:-4]
            _,ink=cv2.threshold(inner,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
            return 'inverse',[x,y,b,d],cv2.copyMakeBorder(ink,9,9,12,12,cv2.BORDER_CONSTANT,value=255)
    # First left-aligned text line, excluding horizontal rules and nearby body rows.
    ink=shadow.copy()
    ink-=cv2.morphologyEx(ink,cv2.MORPH_OPEN,np.ones((1,65),np.uint8))
    connected=cv2.dilate(ink,np.ones((3,15),np.uint8))
    boxes=[cv2.boundingRect(c) for c in cv2.findContours(connected,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]]
    for x,y,b,d in sorted(boxes,key=lambda a:(a[1],a[0])):
        if 27<x<175 and 46<b and 14<=d<=42:
            left=max(0,x-3)
            top=max(0,y-5)
            right=min(w,x+max(200,min(305,b+14)))
            return 'line',[left,top,right-left,y+d+5-top],gray[top:y+d+5,left:right]
    return 'none',[],None

def scan(pdf,baseline):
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
    with ThreadPoolExecutor(max_workers=3) as workers:
        for i,code,calls in workers.map(recognize,jobs):
            results[i].update(code=code,calls=calls)
    return results

def recognize(pair):
    index,image,fallback=pair
    code=parse(read_title(image,7))
    if not code and fallback is not None:
        return index,parse(read_title(fallback,7)),2
    return index,code,1
