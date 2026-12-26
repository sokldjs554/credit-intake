"""Collect signals without labels. Run after locking packet membership."""
from importlib import import_module
from pathlib import Path
from time import perf_counter
import json,sys
from stage81.bench import inputs
from stage82.download import prepare
from stage119.run import collect,base,visual
from . import plan,vit


def collect120(folder,root,dest,mobile):
    dest.mkdir(parents=True,exist_ok=True)
    collect(plan,root,folder,dest/'trace.jsonl')
    base(dest/'trace.jsonl',dest/'legacy.jsonl')
    visual(plan,folder,dest/'visual.jsonl',mobile)


def compare(cache,root,weights,tuned):
    import torch
    torch.set_num_threads(1)
    models=vit.load(weights,tuned)
    for name in ('117','118','119','120'):
        spec=import_module('stage'+name+'.plan')
        folder=cache/name
        prepare(folder,spec.spec())
        dest=root/('dev'+name if name!='120' else 'test')
        dest.mkdir(parents=True,exist_ok=True)
        with (dest/'vit.jsonl').open('x') as f:
            for v,i,s,g in spec.jobs():
                pdf,_=inputs(s,g,folder,v)
                t=perf_counter()
                a=vit.predict(models,pdf)
                print(json.dumps(dict(group=v,packet=i,scores=a,ms=round(1000*(perf_counter()-t),3))),file=f,flush=True)


if __name__=='__main__':
    {'base':collect120,'vit':compare}[sys.argv[1]](*map(Path,sys.argv[2:]))
