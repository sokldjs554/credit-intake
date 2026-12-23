"""Compare on a single read. No issuer, file name, page ranges or gold in this module."""
import json
from pathlib import Path
from time import perf_counter_ns
import torch
from stage64.data import read
from stage65.model import inputs
from stage65.infer import report
from stage66.infer import evidence
from stage66b.infer import setup
from stage66b.policy import decide as legacy
from stage67.engine import signals,backend,recover
from stage67.policy import decide as prior,uncertain,reread
from .policy import context,decide

ROOT=Path(__file__).resolve().parents[1]/'records'


def load(root):
    return (setup(root/'models65',ROOT/'66b/policy.json'),
            backend(root/'models67','focus'),backend(root/'models67','order'),
            json.loads((ROOT/'67/policy.json').read_bytes()))


@torch.inference_mode()
def compare(pdf,models,*,observe=None,page_observer=None):
    if not pdf.startswith(b'%PDF-') or len(pdf)>25*1024**2:
        raise ValueError('invalid PDF')
    start=perf_counter_ns()
    images,text,_,n=read(pdf,page_observer=page_observer)
    m=len(text)-1
    args=inputs(images,text) if m else ()
    read_ms=(perf_counter_ns()-start)/1e6
    if observe is not None:
        observe(tuple(text))
    (a,b,cfg),focus,order,cal=models
    t=perf_counter_ns()
    h=[signals(l,r) for l,r in zip(text,text[1:])]
    z=focus(*args) if m else []
    w=order(*args) if m else []
    model_ms=(perf_counter_ns()-t)/1e6
    t=perf_counter_ns()
    ctx=context(text)
    row=dict(z=z,order=w,h=h,ctx=ctx,ocr=n)
    new=decide(row)
    extra_ms=(perf_counter_ns()-t)/1e6
    t=perf_counter_ns()
    mask=[uncertain(v,f) for v,f in zip(z,h)]
    targets=[i+1 for i,(v,f) in enumerate(zip(z,h)) if n and reread(v,f)]
    alt=recover(pdf,targets) if targets else {}
    k=[signals(text[i],alt[i+1]) if i+1 in alt else f for i,f in enumerate(h)]
    old=prior(dict(z=z,w=[b if flag else a for a,b,flag in zip(z,w,mask)],
                   h=h,k=k,ocr=n),cal)
    prior_extra_ms=(perf_counter_ns()-t)/1e6
    sparse=len(text)>=8 and not any(f['number'] or f['strict_number'] for f in h) and 4*sum(f['heading'] for f in h)<=len(text)
    pair=[dict(evidence(x,y),sparse=sparse) for x,y in zip(text,text[1:])]
    pack=(args[0],args[1][None],torch.tensor([m])) if m else ()
    r=dict(logits=a(*pack).tolist() if m else [],second=b(*pack).tolist() if m else [],hints=pair,ocr=n)
    return dict(**row,k=k,previous=old,candidate=new,legacy=legacy(r,cfg),
                read_ms=read_ms,model_ms=model_ms,extra_ms=extra_ms,prior_extra_ms=prior_extra_ms)


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    args=ap.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize file')
    record=compare(args.pdf.read_bytes(),load(args.root))
    print(json.dumps({k:report(dict(outputs=record[k],ocr=record['ocr']))
                      for k in ('legacy','previous','candidate')},ensure_ascii=False,indent=2))
