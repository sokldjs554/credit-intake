"""Held-out comparison on complete public PDFs merged into image packets."""
import argparse
import json
import os
import time
from io import BytesIO
from pathlib import Path

import torch
from PIL import Image

from tools.demo_split import make_pdf
from .corpus import references,held,manifest,sha
from .diagnose import session
from .propose import Index,propose_pdf

def degrade(page):
    out=BytesIO()
    page.save(out,format='JPEG',quality=35)
    return Image.open(BytesIO(out.getvalue())).convert('RGB')

def compare(documents,index,baseline,variant):
    if variant=='rotate':
        documents=documents[1:]+documents[:1]
    pages=[page for doc in documents for page in doc]
    if variant=='jpeg35':
        pages=[degrade(im) for im in pages]
    if not 2<=len(pages)<=20:
        raise ValueError('page count')
    packet=make_pdf(pages)
    tic=time.perf_counter()
    pred=propose_pdf(packet,baseline,index)
    ms=round(1000*(time.perf_counter()-tic),2)
    bits=[int(i==0) for doc in documents for i in range(len(doc))][1:]
    return dict(pred,truth=bits,variant=variant,comparison_ms=ms)

def run(args):
    if not os.environ.get('TESSDATA_PREFIX'):
        raise ValueError('Set TESSDATA_PREFIX with eng and kor traineddata')
    torch.set_num_threads(1)
    refs=references(args.c22,args.c25)
    prior={sha(im.tobytes()) for _,_,images in refs.values() for im in images}
    baseline=session(args.model)
    index=Index(args.model,refs)
    data=list(held(args.c22,args.folder))
    for _,packet in data:
        for doc in packet:
            for im in doc:
                key=sha(im.tobytes())
                if key in prior:
                    raise ValueError('page overlap')
                prior.add(key)
    with args.output.open('x') as out:
        for variant in ('original','rotate','jpeg35'):
            for i,(domain,docs) in enumerate(data,1):
                r=compare(docs,index,baseline,variant)
                print(json.dumps(dict(r,domain=domain,packet=i)),file=out,flush=True)
                print(variant,i,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ('c22','c25','model','folder','output'):
        parser.add_argument('--'+arg,required=True,type=Path)
    run(parser.parse_args())
