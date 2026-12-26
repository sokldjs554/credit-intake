from pathlib import Path
import sys,json
import torch
from stage110.audit import read,paths,R as base
from stage105.run import collect
from stage115 import plan as first
from stage115.run import predict as initial
from stage116.evaluate import visual
from . import plan,sequence


def trace(name,d):
    if name=='new':
        return d/'trace.jsonl'
    if name in ('trial','second','third'):
        return plan.R.parent/{'trial':'115','second':'116','third':'117'}[name]/'new/trace.jsonl'
    return paths(name,base/name)[0]


def score(name,d):
    torch.set_num_threads(1)
    nets=sequence.load()
    d.mkdir(parents=True,exist_ok=True)
    with (d/'sequence.jsonl').open('x') as f:
        for r in read(trace(name,d)):
            print(json.dumps(dict(group=r['group'],packet=r['packet'],scores=sequence.predict(nets,r))),file=f)


def run(folder,root,dest):
    dest.mkdir(parents=True,exist_ok=True)
    collect(plan,root,folder,dest/'trace.jsonl')
    initial(dest/'trace.jsonl',dest/'inference.jsonl',True)
    visual(plan,folder,dest/'visual.jsonl')
    score('new',dest)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
