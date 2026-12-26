"""Blind paired run. Write only numerical/structural evidence, no PDF text."""
import sys,json,fitz,torch
from collections import defaultdict
from pathlib import Path
from hashlib import sha256
from time import perf_counter
from stage81.bench import inputs
from stage86c.engine import setup,Pool,runtime,compare
from stage82.download import prepare
from .bench import timed
from .fast import FastOCR
from .policy import rank
from .risk import load
from .plan import jobs,spec
from .vlm import select

def run(root,folder,dest):
    torch.set_num_threads(1)
    fitz.set_messages(stream=sys.stderr)
    prepare(folder,spec())
    models,head,risk=setup(root),runtime(),load()
    from itertools import groupby
    with Pool() as pool, FastOCR() as fast, dest.open('x') as f:
        for v,tasks in groupby(jobs(),lambda task:task[0]):
            batch=[];times=[]
            for _,i,s,g in tasks:
                pdf,notice=inputs(s,g,folder,v)
                t=dict(packet=i,sha256=sha256(pdf).hexdigest())
                for name in (('base','fast') if (i+len(batch)//3)%2 else ('fast','base')):
                    r,t[name]=timed(fast if name=='fast' else None,pdf,notice,models,pool,head)
                    if name=='base':a=r
                    else:b=r
                t['aligned']=a['safe']==b['safe']
                if not t['aligned']:raise ValueError('runtime drift, stop before scoring')
                batch.append(dict(b,packet=i,group=v))
                times.append(t)
                print(v,i,flush=True)
            start=perf_counter()
            evidence=rank(batch,risk)
            print(json.dumps(dict(group=v,times=times,rows=evidence,
                    ranking_ms=(perf_counter()-start)*1000,
                    picks=select(evidence) if v=='original' else {})),file=f,flush=True)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
