"""Measure end-to-end cost in isolated CPU processes using the same PDFs."""
import sys
import json
from pathlib import Path
import torch
from stage64.bench import rss
from stage65 import infer as old
from stage53.marks import degraded
from stage59.data import packet
from . import infer
from .plan import R,jobs


def launch(root,dest,mode):
    if sys.platform!='linux' or mode not in ('prior','candidate'):
        raise ValueError('Linux CPU benchmark: prior or candidate')
    torch.set_num_threads(1)
    if mode=='prior':
        bundle=old.load(root/'models65')
        engine=old
    else:
        bundle=infer.setup(root/'models65',R/'policy.json')
        engine=infer
    dest.mkdir(exist_ok=True)
    with (dest/(mode+'.jsonl')).open('x') as f:
        for v,i,s,g in jobs():
            pdf=packet(s,g,root/'66b')
            if v=='jpeg':
                pdf=degraded(pdf,6700+i)[0]
            row,ms=engine.run(pdf,bundle)
            print(json.dumps(dict(variant=v,packet=i,**row,**ms,peak=rss())),file=f,flush=True)
            print(mode,v,i,flush=True)


if __name__=='__main__':
    launch(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
