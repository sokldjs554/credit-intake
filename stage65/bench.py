"""Two independent process measurements, one additional paired ablation run."""
import json
from pathlib import Path
import sys
import torch
import numpy as np
from stage64 import infer as old
from stage64.bench import rss
from stage64.model import pair_text
from stage53.marks import degraded
from stage59.data import packet
from stage64.data import sha,read
from . import infer
from .plan import jobs


def launch(root,dest,mode):
    if sys.platform!='linux':
        raise ValueError('Linux RSS required')
    torch.set_num_threads(1)
    if mode=='fusion':
        bundle=old.load(root/'models64')
    elif mode=='sequence':
        bundle=infer.load(root/'models65')
    elif mode=='controls':
        prior=old.load(root/'models64','vit_text')[0]
        models={k:infer.load(root/'models65',k)[0] for k in ('sequence','local','uniform')}
    else:
        raise ValueError(mode)
    dest.mkdir(exist_ok=True)
    with (dest/(mode+'.jsonl')).open('x') as f,torch.inference_mode():
        for v,i,s,g in jobs():
            pdf=packet(s,g,root/'65')
            if v=='jpeg':
                pdf=degraded(pdf,6500+i)[0]
            if mode=='controls':
                im,t,_,count=read(pdf)
                x,u=infer.inputs(im,t)
                b=torch.tensor([len(u)])
                logits={k:m(x,u[None],b).tolist() for k,m in models.items()}
                txt=torch.from_numpy(np.stack([pair_text(a,c) for a,c in zip(t,t[1:])]))
                logits['vit_text']=prior(torch.stack((x[:-1],x[1:]),dim=1),txt).tolist()
                row=dict(ocr=count,logits=logits)
            else:
                engine=old if mode=='fusion' else infer
                result,timing=engine.run(pdf,bundle)
                row=dict(**result,**timing,peak=rss())
            # PDF trailer IDs may vary. The source pixel hashes are checked by packet().
            print(json.dumps(dict(variant=v,packet=i,**row)),file=f,flush=True)
            print(mode,v,i,flush=True)


if __name__=='__main__':
    launch(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
