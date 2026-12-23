"""Order augmentation on intact documents. Never rearrange pages within a form."""
from pathlib import Path
import sys,random,json
from collections import Counter
import torch
from torch.nn.functional import binary_cross_entropy_with_logits
import numpy as np
from stage65.train import batch,sample,Sequence,digest
from .data import corpus


def permute(group,order):
    docs,x,t,u=group
    if sorted(order)!=list(range(len(docs))):
        raise ValueError('not a permutation')
    offsets=np.cumsum([0]+[d['pages'] for d in docs])
    if offsets[-1]!=len(x) or len(t)!=len(x) or len(t)!=len(u):
        raise ValueError('bad lengths')
    ids=[p for j in order for p in range(offsets[j],offsets[j+1])]
    return [docs[j] for j in order],x[ids],[t[i] for i in ids],[u[i] for i in ids]


def train(root,out):
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    out.mkdir(exist_ok=True)
    data=[]; counts=Counter()
    for split,docs,x,t,u in corpus(root):
        if split!='train' or len(x)<2:
            continue
        apps=sum(d['pages']>1 and (d.get('kind')=='application' or '신청서' in d.get('title','')) for d in docs)
        counts.update(packets=1,pages=len(x),edges=len(x)-1,docs=len(docs),multi_app=apps)
        data.append((docs,x,t,u))
    log=dict(seed=670,counts=counts,models={})
    print(counts,flush=True)
    variants=[]
    for docs,x,t,u in data:
        n=len(docs)
        orders=[list(range(n)),list(reversed(range(n))),list(range(1,n))+[0]]
        variants.append([sample(*permute((docs,x,t,u),a)) for a in orders])
    for name in ['plain','order','focus']:
        torch.manual_seed(670)
        model=Sequence()
        opt=torch.optim.AdamW(model.parameters(),lr=.0017,weight_decay=.02)
        rng=random.Random(670)
        losses=[]
        for epoch in range(16):
            ids=list(range(len(data)));rng.shuffle(ids)
            total=0
            for i in range(0,len(ids),12):
                items=[]
                for j in ids[i:i+12]:
                    variant=rng.choice([0,0,1,2])
                    items.append(variants[j][0 if name=='plain' else variant])
                (x,t,lens),y,w=batch(items,rng)
                z=model(x*(.85+.30*torch.rand(len(x),1,1,1)),t,lens)
                weights=torch.ones_like(w)
                if name=='focus':
                    # Emphasize application interiors and high-loss pairs without
                    # mining held-out cases. Detach to avoid changing loss gradients.
                    err=(z.detach().sigmoid()-y).abs()
                    weights=w*(1+err)
                    weights/=weights.mean()
                loss=binary_cross_entropy_with_logits(z,y,weight=weights,pos_weight=torch.tensor(2.))
                opt.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
                opt.step()
                total+=loss.item()*len(y)
            losses.append(round(total/counts['edges'],6))
        log['models'][name]=dict(loss=losses,digest=digest(model))
        print(name,losses,flush=True)
        torch.save(model.state_dict(),out/(name+'.pt'))
    (out/'training.json').write_text(json.dumps(log,indent=2)+'\n')


if __name__=='__main__':
    train(*map(Path,sys.argv[1:]))
