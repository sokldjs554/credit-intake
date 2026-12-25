"""Independent forms, identical inputs to the two queue policies."""
from pathlib import Path
from time import perf_counter_ns as tick
import json,sys,torch
from stage59.data import packet
from stage67.bench import variant
from stage80.engine import setup,compare,Pool
from .risk import rescore,load
from .plan import jobs

def run(root,out):
    torch.set_num_threads(1)
    base,rank=setup(root),load()
    with Pool() as pool,out.open('x') as f:
        for v,i,s,g in jobs():
            pdf=variant(packet(s,g,root/'80b'),v)
            r=compare(pdf,base,pool)
            t=tick()
            updated=rescore(r,rank)
            elapsed=(tick()-t)/1e6
            print(json.dumps(dict(group=v,packet=i,reranked=updated,rank_extra_ms=elapsed,
                                  **r),separators=(',',':')),file=f,flush=True)
            print(v,i,flush=True)
if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
