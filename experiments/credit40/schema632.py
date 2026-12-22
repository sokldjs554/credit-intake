"""Canonicalize known variations of a single 632 page without exporting any original data."""
import json
import math
from collections import defaultdict
import re
import credit33 as c

def norm(key):
    return re.sub(r'[ _-]+','',key.strip().lstrip('\ufeff').casefold())

PUBLIC = set('dataset image images imageinfo info annotations annotation label labels object objects metadata data bbox boundingbox polygon polygons points text transcription type width height x y w h imagewidth imageheight coordinates vertices segmentation category'.split())

def shape(obj, depth=0):
    # Closed vocabulary. Do not print arbitrary keys, examples, values or file paths.
    if depth>4: return '...'
    if isinstance(obj,list): return '['+(shape(obj[0],depth+1) if obj else '')+']'
    if isinstance(obj,dict):
        seen=set()
        for k,v in obj.items():
            token=norm(k) if norm(k) in PUBLIC else '?'
            sub=shape(v,depth+1) if isinstance(v,(dict,list)) else ''
            seen.add(token+sub)
        return '{'+','.join(sorted(seen))+'}'
    return type(obj).__name__

def unique(items):
    d={}
    for k,v in items:
        c.require(k not in d,'JSON 중복 키')
        d[k]=v
    return d

NONE=object()
def take(obj,*names,default=NONE):
    c.require(isinstance(obj,dict),'객체 필요 · '+names[0])
    matches=[v for k,v in obj.items() if norm(k) in names]
    c.require(len(matches)<2,'모호한 필드 · '+names[0])
    if matches:return matches[0]
    if default is not NONE:return default
    raise c.Stop('빠진 필드 · '+names[0])

def one(obj):
    if isinstance(obj,list):
        c.require(len(obj)==1,'단일 페이지 객체 필요')
        obj=obj[0]
    c.require(isinstance(obj,dict),'객체 형식 확인 필요')
    return obj

def integer(v):
    if type(v) is str and re.fullmatch('[0-9]{1,8}',v):return int(v)
    if type(v) is float and v.is_integer():return int(v)
    c.require(type(v) is int,'정수 좌표 필요')
    return v

def containers(root):
    # Some exports keep dataset metadata separate from images and annotations.
    obj=one(root)
    bag=[obj]
    for _ in range(3):
        sub=take(obj,'dataset',default=None)
        if sub is None:
            sub=take(obj,'data',default=None)
            if not isinstance(sub,dict):break
        if not isinstance(sub,dict) and not (isinstance(sub,list) and len(sub)==1 and isinstance(sub[0],dict)):
            break
        obj=one(sub)
        bag.append(obj)
    for part in bag:
        c.require(take(part,'identifier',default=None)!='IMG_OCR_6_F','71301 자료가 선택됐습니다. 632 VL1을 선택하세요.')
    def locate(*names):
        found=[take(x,*names,default=None) for x in bag]
        found=[v for v in found if v is not None]
        c.require(len(found)==1,'항목 위치 확인 필요 · '+names[0])
        return found[0]
    image=one(locate('images','image','imageinfo'))
    rows=locate('annotations','annotation')
    if isinstance(rows,dict):rows=[rows]
    c.require(isinstance(rows,list) and rows,'빈 주석 또는 목록 형식 오류')
    return image,rows

EPS=1e-7
def coord(v):
    if isinstance(v,str) and re.fullmatch(r'-?[0-9]{1,9}(?:[.][0-9]+)?',v.strip()):
        v=float(v)
    c.require(type(v) in (int,float) and abs(v)<1e9 and math.isfinite(v),'좌표 자료형 오류')
    # Discard only representation noise at a pixel boundary.
    return round(v) if abs(v-round(v))<=EPS else v

def polygon(p,item):
    if isinstance(p,dict):
        pts=take(p,'points')
        if any(norm(k)=='text' for k in item):
            text=take(item,'text')
            c.require(take(p,'text',default=text)==text,'서로 다른 텍스트 후보')
        else:
            text=take(p,'text')
    else:
        pts=p
        text=take(item,'text')
    c.require(isinstance(pts,list),'꼭짓점 목록 필요')
    if len(pts)==1 and isinstance(pts[0],list):pts=pts[0]
    if len(pts)==4 and all(isinstance(v,list) and len(v)==2 for v in pts):
        pts=[n for pair in pts for n in pair]
    if len(pts)==4 and all(isinstance(v,dict) for v in pts):
        pts=[take(v,k) for v in pts for k in ('x','y')]
    c.require(len(pts)==8,'꼭짓점 4개 필요')
    x,y=list(map(coord,pts[::2])),list(map(coord,pts[1::2]))
    c.require(len(set(zip(x,y)))==4,'중복 꼭짓점')
    return (min(x),min(y),max(x),max(y)),text

def rect(b):
    x=coord(take(b,'x'))
    y=coord(take(b,'y'))
    return x,y,coord(x+coord(take(b,'width','w'))),coord(y+coord(take(b,'height','h')))

def inside(box,wh):
    x,y,r,d=box
    w,h=wh
    return 0<=x<r<=w and 0<=y<d<=h

def bounds(box):
    x,y,r,d=box
    return math.floor(x),math.floor(y),math.ceil(r),math.ceil(d)

def pair(polys,boxes):
    # A unique exact match wins. For rounding differences, use the legacy
    # 2-pixel edge tolerance and reject ambiguous pairings rather than zipping.
    c.require(len(polys)==len(boxes),'다각형·박스 개수 불일치')
    index={box:j for j,box in enumerate(boxes)}
    c.require(len(index)==len(boxes),'중복 박스')
    by_origin=defaultdict(list)
    for j,(x,y,_,_) in enumerate(boxes):
        by_origin[(math.floor(x/4),math.floor(y/4))].append(j)
    assigned={}
    choices={}
    for i,(p,_) in enumerate(polys):
        if p in index:
            choices[i]={index[p]}
            continue
        a,b=math.floor(p[0]/4),math.floor(p[1]/4)
        choices[i]={j for x in (a-1,a,a+1) for y in (b-1,b,b+1)
                    for j in by_origin.get((x,y),())
                    if all(abs(u-v)<=2+EPS for u,v in zip(p,boxes[j]))}
    while choices:
        c.require(all(choices.values()),'다각형·박스 불일치 또는 허용 오차 초과')
        certain={i:next(iter(s)) for i,s in choices.items() if len(s)==1}
        c.require(certain,'다각형·박스 연결 모호')
        used=set(certain.values())
        c.require(len(used)==len(certain),'동일 박스에 다각형 중복')
        assigned.update(certain)
        choices={i:s-used for i,s in choices.items() if i not in certain}
    return [boxes[assigned[i]] for i in range(len(polys))]

def grouped(row):
    p=take(row,'polygon','polygons')
    b=take(row,'bbox','boundingbox')
    if not isinstance(b,list):b=[b]
    if not isinstance(p,list) or (p and not isinstance(p[0],dict)):
        p=[p]
    if len(p)>1:
        c.require(not any(norm(k)=='text' for k in row),'복수 다각형과 단일 텍스트')
    return p,b

def parse(raw):
    try:
        doc=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique)
    except (UnicodeError,json.JSONDecodeError):
        raise c.Stop('632 진단 · JSON 인코딩 또는 문법 확인 필요') from None
    try:
        image,rows=containers(doc)
        wh=integer(take(image,'width','imagewidth')),integer(take(image,'height','imageheight'))
        c.require(min(wh)>0 and wh[0]*wh[1]<=32000000,'이미지 크기 확인 필요')
        seen=set()
        eligible=[]
        for row in rows:
            pp,bb=grouped(row)
            polys=[polygon(p,row) for p in pp]
            boxes=[rect(b) for b in bb]
            c.require(all(inside(p,wh) for p,_ in polys),'다각형이 원본 범위 밖이거나 면적 없음')
            c.require(all(inside(b,wh) for b in boxes),'박스가 원본 범위 밖이거나 면적 없음')
            matched=pair(polys,boxes)
            for (_,text),box in zip(polys,matched,strict=True):
                crop=bounds(box)
                c.require(crop not in seen,'같은 페이지 중복 영역')
                seen.add(crop)
                y=c.number(text)
                if 2<=len(y)<=8:
                    eligible.append((crop,y))
        return wh,eligible
    except c.Stop as e:
        raise c.Stop('632 진단 · '+str(e)+' · 구조 '+shape(doc)[:450]) from None
