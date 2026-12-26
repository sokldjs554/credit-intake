"""Train regularized logistic risk. No access to the new packets."""
import json,sys
from pathlib import Path
import torch
from .data import batches,reference
from .risk import features,probability,eligible,review
from .plan import R


def examples(name,root):
    for v,i,s,g,args in batches(name,root):
        for y,r,a,p,h in zip(reference(s,g),*args,strict=True):
            yield features(r,a,p,h),int(y!=r['split']),eligible(r,p)


def fit(root=R):
    torch.set_num_threads(1)
    train=[r for stage in ('117','118') for r in examples(stage,root)]
    cal=list(examples('119',root))
    x,y,_=[torch.tensor(k,dtype=torch.float64) for k in zip(*train)]
    w=torch.zeros(x.size(1),dtype=x.dtype,requires_grad=True)
    opt=torch.optim.LBFGS([w],max_iter=150,line_search_fn='strong_wolfe')
    def closure():
        opt.zero_grad()
        loss=torch.nn.functional.binary_cross_entropy_with_logits(x@w,y,reduction='sum')+w[1:].square().sum()
        loss.backward()
        return loss
    opt.step(closure)
    weights=w.detach().tolist()
    scored=[(probability(x,weights),y) for x,y,ok in cal if ok]
    # Strict comparison, never release the lowest-risk known error or its ties.
    threshold=min([.10]+[q for q,y in scored if y])
    model=dict(weights=weights,threshold=threshold,train=len(train),errors=int(y.sum()),
               calibration=len(cal),eligible=len(scored),released=sum(q<threshold for q,_ in scored))
    loss=[]
    for rank in (False,True):
        model['rerank']=rank
        loss.append(sum(x['split']!=t and not x['priority120']
              for _,i,s,g,args in batches('119',root)
              for x,t in zip(review(*args,model),reference(s,g),strict=True)))
    model.update(outside_inherited_rank=loss[0],outside_learned_rank=loss[1],rerank=loss[1]<loss[0])
    return model


if __name__=='__main__':
    root=Path(sys.argv[1])
    cfg=fit(root)
    print(cfg)
    with (root/'risk.json').open('x') as f:json.dump(cfg,f,indent=2)
