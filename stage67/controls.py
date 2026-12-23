"""Model ablations on identical native PDF features. No OCR or PDF time in latency."""
from pathlib import Path
import json,sys
from time import perf_counter_ns as now
import torch
from stage59.data import packet
from stage64.data import read
from stage65.model import inputs
from stage64.bench import rss
from .engine import backend
from .plan import jobs
from .policy import uncertain
from .engine import signals

NAMES=['plain','order','focus','fp32','int8']


@torch.inference_mode()
def measure(args,models,hints):
    x,t=args
    vals={name:fn(x,t) for name,fn in models.items()}
    mask=[uncertain(v,h) for v,h in zip(vals['focus'],hints,strict=True)]
    def two(x,t,force=False):
        z=models['focus'](x,t)
        picks=[uncertain(v,a) for v,a in zip(z,hints,strict=True)]
        return models['order'](x,t) if any(picks) or force else z
    funcs=dict(models,select=two,always=lambda x,t:two(x,t,True))
    elapsed={name:[] for name in funcs}
    names=list(funcs)
    for j in range(12):
        for name in names[j%len(names):]+names[:j%len(names)]:
            t0=now()
            funcs[name](x,t)
            if j>=2:
                elapsed[name].append(round((now()-t0)/1e6,6))
    return dict(values=vals,mask=mask,ms=elapsed)


def main(root,out):
    torch.set_num_threads(1)
    models={n:backend(root/'models67',n) for n in NAMES}
    with out.open('x') as f:
        for v,i,s,g in jobs():
            if v not in ('original','reordered'):
                continue
            im,text,_,_=read(packet(s,g,root/'67'))
            result=measure(inputs(im,text),models,[signals(a,b) for a,b in zip(text,text[1:])])
            print(json.dumps(dict(group=v,packet=i,**result)),file=f,flush=True)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
