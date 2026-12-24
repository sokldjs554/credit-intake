"""Paired CPU runs, common image and text extraction."""
from pathlib import Path
import json,sys
import torch
from stage59.data import packet
from stage67.bench import variant
from .plan import jobs
from .engine import setup,compare


def run(root,out):
    torch.set_num_threads(1)
    models=setup(root)
    cache={}
    with out.open('x') as f:
        for v,i,s,g in jobs():
            key=tuple(g)
            if key not in cache:
                cache[key]=packet(s,g,root/'72b')
            pdf=variant(cache[key],v)
            r=compare(pdf,models)
            print(json.dumps(dict(group=v,packet=i,**r),separators=(',',':')),file=f,flush=True)
            print(v,i,flush=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
