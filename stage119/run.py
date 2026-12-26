"""Produce signal files independently from the reference labels used in scoring."""
import sys,json
from pathlib import Path
from time import perf_counter
from importlib import import_module
import torch
from stage81.bench import inputs
from stage82.download import prepare
from stage105.run import collect
from stage115.run import predict as base
from .model import load,predict


def visual(spec,folder,path,weight):
    torch.set_num_threads(1)
    models=load(weight)
    prepare(folder,spec.spec())
    with path.open('x') as f:
        for v,i,s,g in spec.jobs():
            pdf,_=inputs(s,g,folder,v)
            start=perf_counter()
            scores=predict(models,pdf)
            print(json.dumps(dict(group=v,packet=i,scores=scores,
                  ms=round(1000*(perf_counter()-start),3))),file=f,flush=True)


if __name__=='__main__':
    spec=import_module('stage'+sys.argv[1]+'.plan')
    folder,root,dest,weight=map(Path,sys.argv[2:])
    dest.mkdir(parents=True,exist_ok=True)
    if sys.argv[1]=='119':
        collect(spec,root,folder,dest/'trace.jsonl')
        base(dest/'trace.jsonl',dest/'baseline.jsonl',True)
    visual(spec,folder,dest/'visual.jsonl',weight)
