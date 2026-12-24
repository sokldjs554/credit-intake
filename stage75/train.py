"""Fit an auditable CPU risk head to errors of past policy versions."""
import json,sys
from pathlib import Path
from importlib import import_module
import torch
from torch import nn
from .risk import R,vector,predict

TRAIN=('71','71b','71c','72','72b')
DEV=('73','74')

def examples(stages):
    seen=set()
    for tag in stages:
        plan=import_module('stage'+tag+'.plan')
        lines=(plan.R/'output.jsonl').read_bytes().splitlines()
        for (v,i,s,g),line in zip(plan.jobs(),lines,strict=True):
            d=json.loads(line)
            if (v,i)!=(d['group'],d['packet']):
                raise ValueError('packet alignment')
            if v=='repeat':
                continue
            truth=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            issuer=s['docs'][g[0]]['issuer'].replace(' ','')
            for j,(b,y) in enumerate(zip(d['new'],truth,strict=True)):
                yield issuer,tag,v,vector(d,j,b),int(y!=b['split']),b['review'],b['priority'],abs(d['z'][j])

def fit():
    torch.manual_seed(75)
    torch.set_num_threads(1)
    tr=list(examples(TRAIN))
    va=list(examples(DEV))
    groups=[set(a[0] for a in z) for z in (tr,va)]
    if groups[0]&groups[1]:
        raise ValueError('issuer leakage')
    def arrays(samples):
        return (torch.tensor([list(a[3].values()) for a in samples],dtype=torch.float64),
                torch.tensor([a[4] for a in samples],dtype=torch.float64))
    x,y=arrays(tr)
    u,v=arrays(va)
    mu=x.mean(0)
    sd=x.std(0).clamp_min(.04)
    x,u=[((z-mu)/sd).clamp(-4,4) for z in (x,u)]
    net=nn.Sequential(nn.Linear(x.shape[1],12),nn.Tanh(),nn.Linear(12,1)).double()
    opt=torch.optim.AdamW(net.parameters(),lr=.018,weight_decay=.03)
    loss=nn.BCEWithLogitsLoss()
    history=[]
    best=None
    for epoch in range(1,101):
        opt.zero_grad()
        train=loss(net(x).flatten(),y)
        train.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if epoch%5:
            continue
        with torch.no_grad():
            logits=net(u).flatten()
            val=loss(logits,v).item()
            history.append(dict(epoch=epoch,bce=train.item(),dev=val))
            if best is None or val<best['loss']:
                best=dict(epoch=epoch,loss=val,keys=list(tr[0][3]),mean=mu.tolist(),std=sd.tolist(),
                    layers=[[m.weight.tolist(),m.bias.tolist()] for m in (net[0],net[2])])
                expected=logits.sigmoid().tolist()
    err=max(abs(p-predict(best,a[3])) for a,p in zip(va,expected,strict=True))
    if err>1e-10:
        raise ArithmeticError('inference parity')
    details=dict(train=len(tr),errors=int(y.sum()),dev=len(va),dev_errors=int(v.sum()),
        issuers=list(map(len,groups)),epoch=best['epoch'],max_diff=err,history=history)
    for tag in DEV:
        vals=[a for a in va if a[1]==tag]
        for view in sorted(set(a[2] for a in vals)):
            batch=[a for a in vals if a[2]==view]
            def misses(score):
                ranked=sorted([a for a in batch if a[5]],key=lambda a:(-score(a),a[7]))
                return sum(a[4] for a in batch)-sum(a[4] for a in ranked[:len(batch)//5])
            details[tag+'_'+view]=[misses(lambda a:a[6]),misses(lambda a:predict(best,a[3]))]
    return best,details

if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    model,detail=fit()
    for name,d in [('model',model),('training',detail)]:
        with (out/(name+'.json')).open('x') as f:
            print(json.dumps(d,indent=2),file=f)
    print({k:v for k,v in detail.items() if k!='history'})
