"""Collect features on stage 65 only. Check both prior engines before calibrating."""
from pathlib import Path
import sys,json
import torch
from stage65.plan import R,spec
from stage65 import infer as baseline
from stage53.marks import degraded
from stage59.data import packet
from audit60 import rows
from .infer import extract


def collect(root,file):
    torch.set_num_threads(1)
    uniform=baseline.load(root/'models65','uniform')[0]
    prev=baseline.load(root/'models65')
    s=spec()
    old=rows(R/'sequence.jsonl')
    aux=rows(R/'controls.jsonl')
    with file.open('x') as f:
        for r,c in zip(old,aux,strict=True):
            i,v=r['packet'],r['variant']
            if v not in ('original','jpeg'):
                continue
            g=s['packets'][i-1]
            pdf=packet(s,g,root/'65')
            if v=='jpeg':
                pdf=degraded(pdf,6500+i)[0]
            y,_=baseline.run(pdf,prev)
            if y['outputs']!=r['outputs']:
                raise ValueError('baseline drift')
            x,_=extract(pdf,uniform)
            if x['logits']!=c['logits']['uniform']:
                raise ValueError('uniform drift')
            print(json.dumps(dict(variant=v,packet=i,**x)),file=f,flush=True)
            print(v,i,flush=True)


if __name__=='__main__':
    collect(Path(sys.argv[1]),Path(sys.argv[2]))
