"""Generate isolated calibration inputs plus JPEG regressions before holdout."""
from pathlib import Path
import json,sys
import torch
from stage66b.plan import spec
from stage66.plan import spec as earlier
from stage59.data import packet
from stage53.marks import degraded
from .engine import backend,run


def collect(root,out):
    torch.set_num_threads(1)
    primary,second=[backend(root/'models67',k) for k in ('focus','order')]
    with out.open('x') as f:
        for step,plan,indices,seed in [('66b',spec(),range(16),6700),('66',earlier(),[6,10],6600)]:
            for i in indices:
                b=packet(plan,plan['packets'][i],root/step)
                for v in (['original','jpeg'] if step=='66b' else ['jpeg']):
                    pdf=b if v=='original' else degraded(b,seed+i+1)[0]
                    row,_=run(pdf,primary,second)
                    print(json.dumps(dict(source=step,packet=i+1,variant=v,**row)),file=f,flush=True)
                    print(step,i+1,v,flush=True)


if __name__=='__main__':
    collect(*map(Path,sys.argv[1:]))
