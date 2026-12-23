"""Timing-only follow-up. No post-test policy updates."""
from pathlib import Path
import json,sys
from time import perf_counter_ns as clock
import torch
from stage59.data import packet
from stage67.bench import variant
from audit60 import rows
from .engine import load,compare,previous
from .policy import decide
from .features import describe,geometry
from .plan import jobs,R

def shared(pdf,bundle):
    models,head=bundle
    seen=[]
    def observe(page,arr,text):
        seen.append(describe(page,arr,text))
    r=previous(pdf,models,page_observer=observe)
    r['features']=geometry(seen)
    r['layout']=decide(r,head)
    return r

def check(ref,trial):
    for k,v in ref.items():
        if not k.endswith('_ms') and k not in ('packet','group') and v!=trial[k]:
            raise ValueError('prediction changed: '+k)

def run(root,out):
    torch.set_num_threads(1)
    models=load(root)
    data=rows(R/'output.jsonl')
    with out.open('x') as f:
        for (v,i,s,g),ref in zip(jobs(),data,strict=True):
            if (v,i)!=(ref['group'],ref['packet']):
                raise ValueError('order')
            if v=='repeat':
                continue
            pdf=variant(packet(s,g,root/'69'),v)
            timings={'shared':[],'separate':[]}
            if v=='original':
                for fn in [shared,compare]:
                    check(ref,fn(pdf,models))
            # Each original is run twice per path after warmup in opposite orders.
            for turn in range(2 if v=='original' else 1):
                methods=[('shared',shared),('separate',compare)] if v=='original' else [('shared',shared)]
                for name,fn in (methods if (turn+i)%2 else methods[::-1]):
                    start=clock()
                    r=fn(pdf,models)
                    ms=(clock()-start)/1e6
                    check(ref,r)
                    timings[name].append(ms)
            print(json.dumps(dict(group=v,packet=i,equal=True,**timings)),file=f,flush=True)
            print(v,i,flush=True)
if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
