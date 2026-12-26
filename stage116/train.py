"""Train only on previously evaluated PDF packets; never sample-transform a holdout into train."""
from pathlib import Path
import json,sys,os
import torch
from torch.nn import functional as F
from stage81.bench import inputs
from stage82.download import prepare
from stage110.audit import SPECS
from stage115 import plan
from .visual import Restart,indices,pages


def build(base):
    imgs,idx,targets=[],[],[]
    n=0
    sources=[(SPECS[n],k) for n,k in [('dev94',95),('dev100',100),('dev105',105),('external',110),('branch',110)]]
    for spec,k in sources+[(plan,115)]:
        folder=base/('k'+str(k))/'src'
        prepare(folder,spec.spec())
        for v,i,s,g in spec.jobs():
            if v not in ('original','reordered','skew'):
                continue
            pdf,_=inputs(s,g,folder,v)
            x=pages(pdf)
            y=sum(([1]+[0]*(s['docs'][key]['pages']-1) for key in g),[])[1:]
            if len(x)!=len(y)+1:raise ValueError('misaligned')
            imgs.append(x)
            idx.append(indices(len(x))+n)
            targets.extend(y)
            n+=len(x)
    return torch.cat(imgs),torch.cat(idx),torch.tensor(targets,dtype=torch.float32)


def fit(data,dest):
    torch.set_num_threads(min(2, max(1,int(os.environ.get("OMP_THREAD_LIMIT","2")))))
    torch.use_deterministic_algorithms(True)
    x,i,y=data
    dest.mkdir(parents=True,exist_ok=True)
    log=dict(pages=len(x),edges=len(i),starts=int(y.sum()),loss=[])
    weights=[]
    for seed in [116,117,118]:
        torch.manual_seed(seed)
        m=Restart()
        opt=torch.optim.AdamW(m.parameters(),lr=.003,weight_decay=.04)
        curve=[]
        for epoch in range(30):
            # Page-level geometric and intensity perturbations preserve within-packet pairing.
            m.train()
            grid=torch.eye(2,3).repeat(len(x),1,1)
            grid[:,:,2]=torch.empty(len(x),2).uniform_(-.035,.035)
            grid[:,0,0]=grid[:,1,1]=torch.empty(len(x)).uniform_(.96,1.04)
            aug=F.grid_sample(x,F.affine_grid(grid,x.size(),align_corners=False),align_corners=False)
            aug=aug*torch.empty(len(x),1,1,1).uniform_(.8,1.2)
            for ids in torch.randperm(len(i)).split(64):
                sub,links=torch.unique(i[ids],return_inverse=True)
                logits=m(aug[sub],links)
                loss=sum(scale*F.binary_cross_entropy_with_logits(z,y[ids]) for scale,z in zip((1,.4,.3),logits))
                opt.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(m.parameters(),5,error_if_nonfinite=True)
                opt.step()
            with torch.no_grad():
                z=m.eval()(x,i)[0]
                curve.append([epoch+1,F.binary_cross_entropy_with_logits(z,y).item(),int(((z>=0)!=y).sum())])
        log['loss'].append(dict(seed=seed,curve=curve))
        print(seed,curve[-1],flush=True)
        weights.append(m.state_dict())
    torch.save(weights,dest/'visual.pt')
    (dest/'training.json').write_text(json.dumps(log,indent=2)+'\n')


if __name__=='__main__':
    fit(build(Path(sys.argv[1])),Path(sys.argv[2]))
