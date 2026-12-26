"""Fit only on the two development sets, with grouped out-of-fold diagnostics."""
from pathlib import Path
import json
from .plan import R
from .audit import aligned
from .policy import features


def fit():
    import torch
    from torch.nn import functional as F
    torch.set_num_threads(1)
    X,Y,G=[],[],[]
    for stage in ('117','118'):
        for v,i,s,g,scores,row,prior in aligned(stage,R/('dev'+stage)):
            y=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            for j,(a,b,t) in enumerate(zip(scores,prior,y,strict=True)):
                G.append((stage,i))
                X.append(features(a,b,row,j))
                Y.append(t)
    x,y=torch.tensor(X,dtype=torch.float64),torch.tensor(Y,dtype=torch.float64)
    def fit_fold(train):
        w=torch.zeros(x.shape[1],dtype=x.dtype,requires_grad=True)
        opt=torch.optim.LBFGS([w],max_iter=100,line_search_fn='strong_wolfe')
        def step():
            opt.zero_grad()
            l=F.binary_cross_entropy_with_logits(x[train]@w,y[train],reduction='sum')+.5*w[1:].square().sum()
            l.backward()
            return l
        opt.step(step)
        return w.detach()
    z=torch.zeros_like(y)
    for group in sorted(set(G)):
        mask=torch.tensor([g==group for g in G])
        z[mask]=x[mask]@fit_fold(~mask)
    w=fit_fold(torch.ones_like(y,dtype=torch.bool))
    return dict(groups=len(set(G)),n=len(y),weights=w.tolist(),held_out_group_scores=z.sigmoid().tolist())


if __name__=='__main__':
    with (R/'calibration.json').open('x') as f:json.dump(fit(),f,indent=2)
