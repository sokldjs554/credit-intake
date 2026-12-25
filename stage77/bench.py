"""Rotate the execution order. Do not cache any prediction across methods."""
from pathlib import Path
import json,sys
from itertools import permutations
from time import perf_counter_ns as clock
import torch
from stage59.data import packet
from stage67.bench import variant
from stage76.engine import compare as prior
from .engine import setup,compare,Pool
from .plan import jobs

ORDERS=list(permutations(('76','77')))


def measure(pdf,models,pool,order):
    results={}
    times={}
    for name in order:
        t=clock()
        results[name]=(prior if name=='76' else compare)(pdf,models,pool)
        times[name]=(clock()-t)/1e6
    b,r=results['76'],results['77']
    for k in b:
        if not k.endswith('_ms') and b[k]!=r['baseline' if k=='new' else k]:
            raise ValueError('common inputs differ '+k)
    return dict(**r,sequence=order,elapsed_ms=times,
                forward_ms={m:x['model_ms'] for m,x in results.items()})


def run(root,path):
    torch.set_num_threads(1)
    models=setup(root)
    t=clock()
    with Pool() as pool,path.open('x') as f:
        init=(clock()-t)/1e6
        for j,(v,i,s,g) in enumerate(jobs()):
            pdf=variant(packet(s,g,root/'77'),v)
            out=measure(pdf,models,pool,ORDERS[j%2])
            print(json.dumps(dict(group=v,packet=i,pool_init_ms=init,**out),separators=(',',':')),file=f,flush=True)
            print(v,i,{k:round(n) for k,n in out['elapsed_ms'].items()},flush=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
