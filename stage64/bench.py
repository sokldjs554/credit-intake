"""One engine per process for whole-PDF latency and high-water marks."""
import json
import resource
import statistics
import sys
from pathlib import Path
from time import perf_counter_ns

import torch
from stage53.marks import degraded
from stage59.data import packet
from .infer import load, prepare, predict, run
from .train import MODES
from audit64 import jobs


def rss():
    return dict(self_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)


def launch(root, output, engine):
    torch.set_num_threads(1)
    if sys.platform!='linux':
        raise RuntimeError("RSS protocol requires Linux")
    if engine=='legacy':
        from stage63.infer import setup, infer
        bundle=setup(root)
    elif engine=='fusion':
        bundle=load(root/'models64')
    elif engine=='variants':
        models={m:load(root/'models64',m)[0] for m in MODES}
    else:
        raise ValueError(engine)
    output.mkdir(exist_ok=True)
    initial=rss()
    with (output/(engine+'.jsonl')).open('x') as f:
        for v,i,s,g in jobs():
            pdf=packet(s,g,root/'64')
            if v=='jpeg':
                pdf=degraded(pdf,6400+i)[0]
            if engine=='legacy':
                result,ms=infer(pdf,*bundle)
                row=dict(edges=result['proposed'],ms=ms['total_ms'])
            elif engine=='fusion':
                result,ms=run(pdf,bundle)
                row=dict(**result,**ms)
            else:
                inp,count=prepare(pdf)
                row=dict(ocr=count,logits={},forward_ms={})
                for m,model in models.items():
                    row['logits'][m]=predict(model,inp)
                    laps=[]
                    for _ in range(7):
                        t=perf_counter_ns()
                        predict(model,inp)
                        laps.append((perf_counter_ns()-t)/1e6)
                    row['forward_ms'][m]=statistics.median(laps)
            print(json.dumps(dict(variant=v,packet=i,initial=initial,peak=rss(),**row)),
                  file=f,flush=True)
            print(engine,v,i,flush=True)


if __name__=='__main__':
    launch(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
