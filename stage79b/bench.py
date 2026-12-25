"""Paired CPU timings of the existing prefix and the full augmented pipeline."""
from pathlib import Path
import json,sys
from time import perf_counter_ns as clock
import torch
from stage59.data import packet
from stage67.bench import variant
from .engine import setup,compare,Pool
from .plan import jobs


def run(root,path):
    torch.set_num_threads(1)
    models=setup(root)
    t=clock()
    with Pool() as pool,path.open('x') as f:
        init=(clock()-t)/1e6
        for v,i,s,g in jobs():
            pdf=variant(packet(s,g,root/'79b'),v)
            out=compare(pdf,models,pool)
            print(json.dumps(dict(group=v,packet=i,pool_init_ms=init,**out),separators=(',',':')),file=f,flush=True)
            print(v,i,{k:round(n) for k,n in out['elapsed_ms'].items()},flush=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
