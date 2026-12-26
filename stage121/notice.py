"""Recognize an announcement cover without using the file name or issuer."""
from importlib import import_module
from pathlib import Path
import re,sys,json
from stage119.anchors import clean

NOTICE=re.compile('공고|모집|선발계획|모집요강|채용안내|선발안내|지원계획|전형일정|지원안내|신청안내|공개채용')


def cover(pdf,reader):
    import fitz
    from stage95.fast import recognize
    with fitz.open(stream=pdf,filetype='pdf') as f:
        p=f[0]
        rect=p.rect
        rect.y1=rect.y0+.24*rect.height
        txt=clean(p.get_text(sort=True,clip=rect))
        if len(txt)<12:
            scale=950/p.rect.width
            txt=clean(recognize(reader,p.get_pixmap(clip=rect,matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)))
    return bool(NOTICE.search(txt[:130]))


def collect(cache,dest,name,reader):
    from stage81.bench import inputs
    from stage82.download import prepare
    spec=import_module('stage'+name+'.plan')
    prepare(cache/name,spec.spec())
    with (dest/('notice'+name+'.jsonl')).open('x') as f:
        for v,i,s,g in spec.jobs():
            pdf,_=inputs(s,g,cache/name,v)
            print(json.dumps(dict(group=v,packet=i,notice=cover(pdf,reader))),file=f,flush=True)


if __name__=='__main__':
    from stage76.reader import Reader
    from .layout import DEVELOPMENT
    reader=Reader()
    try:
        for name in ('120b','120','119','117','118','121'):
            collect(Path(sys.argv[1]),Path(sys.argv[2]),name,reader)
    finally:reader.close()
