"""Read only inconsistent headers. A number gap is never a substitute for OCR."""
import re
from stage72.reader import fitz,np,slope,rotate,band,read_title
from .policy import route,heading


def aligned(page):
    scale=min(960/page.rect.width,1600/page.rect.height)
    p=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
    x=np.frombuffer(p.samples,np.uint8).reshape(p.height,p.width)
    angle=slope(x)[0]
    return rotate(x,angle) if .35<=abs(angle)<=5 else x


def scan(pdf,r):
    reasons=route(r)
    items=[dict(trigger=k,code='',roster=False,standalone=False,parent=False,calls=0) for k in reasons]
    if not any(reasons):
        return items
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        if len(doc)!=len(items):
            raise ValueError('page count mismatch')
        for i,entry in enumerate(items):
            if not reasons[i]:
                continue
            line=read_title(band(aligned(doc[i])),6)
            entry.update(heading(line),calls=1)
            if entry['roster'] and reasons[i]=='possible_continuation':
                text=read_title(aligned(doc[i-1])[:230,35:-35],11)
                entry.update(calls=2,parent=bool(re.search(
                    '소개서|단체현황|팀현황|조직현황|구성현황|회원현황|기업현황|인력현황',
                    re.sub('[^가-힣]','',text[:75]))))
    return items
