"""Only aggregate timings, scores, and boolean evidence are persisted."""
from pathlib import Path
from io import BytesIO
from time import perf_counter_ns as clock
import json,sys,hashlib
import fitz
import torch
from PIL import Image
from stage59.data import packet
from stage66b import infer as baseline
from stage64.bench import rss
from .plan import jobs,R
from .engine import run,backend


def variant(pdf,v):
    if v not in ('jpeg','low','skew'):
        return pdf
    with fitz.open(stream=pdf,filetype='pdf') as doc,fitz.open() as out:
        for i,p in enumerate(doc):
            w,h=p.rect.width,p.rect.height
            scale=min(960/w,1400/h)*(.65 if v=='low' else 1.)
            pix=p.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
            img=Image.frombytes('L',(pix.width,pix.height),pix.samples)
            if v=='skew':
                img=img.rotate(1.5*(-1)**i,resample=Image.Resampling.BICUBIC,fillcolor=255)
            b=BytesIO()
            img.save(b,'JPEG',quality=65)
            out.new_page(width=w,height=h).insert_image(p.rect,stream=b.getvalue())
        return out.tobytes()


def trial(root,out,mode):
    torch.set_num_threads(1)
    if mode not in ('prior','new'):
        raise ValueError('mode')
    out.mkdir(exist_ok=True)
    if mode=='prior':
        bundle=baseline.setup(root/'models65',R.parent/'66b/policy.json')
    else:
        models=[backend(root/'models67',name) for name in ('focus','order')]
        policy=json.loads((R/'policy.json').read_bytes())
    cache={}
    with (out/(mode+'.jsonl')).open('x') as f:
        for v,i,s,g in jobs():
            key=tuple(g)
            if key not in cache:
                cache[key]=packet(s,g,root/'67')
            pdf=variant(cache[key],v)
            if mode=='prior':
                r,ms=baseline.run(pdf,bundle)
                row=dict(outputs=r['outputs'],ocr=r['ocr'])
            else:
                row,ms=run(pdf,*models,policy)
            print(json.dumps(dict(group=v,packet=i,**row,**ms,peak=rss())),file=f,flush=True)
            print(mode,v,i,flush=True)


if __name__=='__main__':
    trial(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
