"""Paired, uncached inference from identical bytes, including actual OCR calls."""
from pathlib import Path
import json,sys
from time import perf_counter_ns
import torch
from stage59.data import packet
from stage67.bench import variant
from stage74.engine import compare as previous
from .engine import compare,setup
from .plan import jobs

def timed(fn,pdf,models):
    start=perf_counter_ns()
    result=fn(pdf,models)
    elapsed=(perf_counter_ns()-start)/1e6
    return result,elapsed

def pair(pdf,models,reverse):
    methods=[('prior',previous),('current',compare)]
    out={}
    for name,fn in methods[::(-1 if reverse else 1)]:
        r,elapsed=timed(fn,pdf,models[0] if name=='prior' else models)
        out[name]=r
        out[name+'_ms']=elapsed
    old=out.pop('prior')
    new=out.pop('current')
    for k in ('z','prev','markers','ocr','order','guard'):
        if old[k]!=new[k]:
            raise ValueError('different common input '+k)
    if old['new']!=new['old'] or old['evidence']!=new['evidence']:
        raise ValueError('different 74 decisions')
    ref={k:old[k] for k in ('recovery_ms','model_ms','calls')}
    return dict(**new,baseline=ref,first='current' if reverse else 'prior',**out)

def run(root,path):
    torch.set_num_threads(1)
    models=setup(root)
    with path.open('x') as f:
        for v,i,s,g in jobs():
            pdf=variant(packet(s,g,root/'75'),v)
            reverse=bool((i+int(v in ('repeat','low')))%2)
            r=pair(pdf,models,reverse)
            print(json.dumps(dict(group=v,packet=i,**r),separators=(',',':')),file=f,flush=True)
            print(v,i,flush=True)

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
