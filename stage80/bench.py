"""Paired, separately timed PDF inferences. Source fetch and generation are excluded."""
from pathlib import Path
from time import perf_counter_ns as clock
from hashlib import sha256
import json,sys,torch
from stage59.data import packet
from stage67.bench import variant
from stage79b.engine import compare as baseline
from .engine import setup,compare,Pool
from .plan import jobs

def run(root,out):
    torch.set_num_threads(1)
    models=setup(root)
    with Pool() as old,Pool() as new,out.open('x') as f:
        for v,i,s,g in jobs():
            pdf=variant(packet(s,g,root/'80'),v)
            order=['79b','80']
            if (i+int(v=='repeat'))%2:
                order.reverse()
            times={}
            result={}
            for name in order:
                fn,pool=(baseline,old) if name=='79b' else (compare,new)
                t=clock()
                result[name]=fn(pdf,models,pool)
                times[name]=(clock()-t)/1e6
            r=result['80']
            b=result['79b']
            same=all(b[k]==r[k] for k in ('ink','visual','signals74','calls','z','window'))
            print(json.dumps(dict(group=v,packet=i,pdf_hash=sha256(pdf).hexdigest(),elapsed_ms=times,
                bench_order=order,parity=same,control=b['new'],**r),separators=(',',':')),file=f,flush=True)
            print(v,i,same,round(times['79b']),round(times['80']),flush=True)
if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
