"""Rotate the execution order. Do not cache any prediction across methods."""
from pathlib import Path
import json,sys
from itertools import permutations
from time import perf_counter_ns as clock
import torch
from stage59.data import packet
from stage67.bench import variant
from stage74.engine import compare as reference
from stage75.engine import compare as prior
from .engine import setup,compare,Pool
from .plan import jobs

ORDERS=list(permutations(('74','75','76')))


def measure(pdf,models,pool,order):
    methods={'74':lambda:reference(pdf,models[0]),
             '75':lambda:prior(pdf,models),
             '76':lambda:compare(pdf,models,pool)}
    times={}
    results={}
    for name in order:
        t=clock()
        results[name]=methods[name]()
        times[name]=(clock()-t)/1e6
    a,b,r=(results[str(n)] for n in (74,75,76))
    for k in ('z','prev','markers','ocr','order','guard','evidence','calls','routes'):
        if not a[k]==b[k]==r[k]:
            raise ValueError('common inputs differ '+k)
    if not a['new']==b['old']==r['old'] or b['risk']!=r['risk']:
        raise ValueError('baseline mismatch')
    return dict(**r,prior_regions=b['regions'],prior75=b['new'],sequence=order,
                elapsed_ms=times,prior_label_ms=b['label_ms'],
                forward_ms={m:x['model_ms'] for m,x in results.items()})


def run(root,path):
    torch.set_num_threads(1)
    models=setup(root)
    t=clock()
    with Pool() as pool,path.open('x') as f:
        init=(clock()-t)/1e6
        for j,(v,i,s,g) in enumerate(jobs()):
            pdf=variant(packet(s,g,root/'76'),v)
            out=measure(pdf,models,pool,ORDERS[j%6])
            print(json.dumps(dict(group=v,packet=i,pool_init_ms=init,**out),separators=(',',':')),file=f,flush=True)
            print(v,i,{k:round(n) for k,n in out['elapsed_ms'].items()},flush=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
