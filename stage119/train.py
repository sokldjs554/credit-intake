"""Tune MobileNet's final pointwise convolution with a separate, fixed development set."""
from pathlib import Path
from importlib import import_module
from copy import deepcopy
import sys,json,torch
from torch.nn.functional import binary_cross_entropy_with_logits as loss
from stage81.bench import inputs
from stage82.download import prepare
from .model import backbone,pages,PagePair

TRAIN='79 79b 80 80b 81 81b 81c 82 82b 86 86b 86c 95 100 105 110 115 116'.split()
DEV=['117','118']


def build(stem,stages,root):
    imgs,edges,labels,first,last=[],[],[],[],[]
    count=0
    for name in stages:
        spec=import_module('stage'+name+'.plan')
        folder=root/name
        prepare(folder,spec.spec())
        for v,i,s,g in spec.jobs():
            if v not in ('original','reordered','skew'):continue
            pdf,_=inputs(s,g,folder,v)
            y=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])
            x=pages(pdf)
            if len(x)!=len(y):raise ValueError('page count')
            with torch.no_grad():
                imgs.append(stem(x))
            edges.extend([[count+j-1,count+j] for j in range(1,len(x))])
            labels.extend(y[1:])
            first.extend(y)
            last.extend(y[1:]+[1])
            count+=len(y)
        print(name,'pages',count,flush=True)
    return torch.cat(imgs),torch.tensor(edges),*[torch.Tensor(a) for a in [labels,first,last]]


def train(root,path,dest):
    torch.set_num_threads(1)
    torch.manual_seed(119)
    torch.use_deterministic_algorithms(True)
    stem,last=backbone(path)
    x,i,y,s,e=build(stem,TRAIN,root)
    u,j,t,_,_=build(stem,DEV,root)
    log=dict(train=TRAIN,selection=DEV,pages=len(x),edges=len(i),starts=int(y.sum()),dev_edges=len(j),epochs=[])
    init=last[0].weight.detach().clone()
    net=PagePair(last)
    opt=torch.optim.AdamW([dict(params=net.last.parameters(),lr=.0004),
        dict(params=[p for n,p in net.named_parameters() if not n.startswith('last.')],lr=.001)],weight_decay=.03)
    best=None
    for epoch in range(20):
        net.train()
        total=0.
        for ids in torch.randperm(len(i)).split(64):
            sub,links=torch.unique(i[ids],return_inverse=True)
            z,a,b=net(x[sub],links)
            l=loss(z,y[ids])+.45*(loss(a,s[sub])+loss(b,e[sub]))
            opt.zero_grad(set_to_none=True)
            l.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),3,error_if_nonfinite=True)
            opt.step()
            total+=l.item()*len(ids)
        with torch.no_grad():
            parts=[]
            net.eval()
            for ids in torch.arange(len(j)).split(64):
                sub,links=torch.unique(j[ids],return_inverse=True)
                parts.append(net(u[sub],links)[0])
            z=torch.cat(parts)
            score=loss(z,t).item()
            row=dict(epoch=epoch+1,train=total/len(i),dev=score,over=int(((z>=0)&(t==0)).sum()),
                     missed=int(((z<0)&(t==1)).sum()),delta_norm=float((last[0].weight-init).norm()))
            log['epochs'].append(row)
            print(row,flush=True)
            if best is None or score<best:
                best=score
                state=deepcopy(net.state_dict())
                log['selected']=row
    if log['selected']['delta_norm']<=0:raise ValueError('no backbone change')
    dest.mkdir(parents=True,exist_ok=True)
    with (dest/'pair.pt').open('xb') as f:torch.save(state,f)
    with (dest/'training.json').open('x') as f:json.dump(log,f,indent=2)


if __name__=='__main__':
    train(*map(Path,sys.argv[1:]))
