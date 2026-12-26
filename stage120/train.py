from pathlib import Path
from copy import deepcopy
import torch,sys,json
from torch.nn.functional import binary_cross_entropy_with_logits as loss
from stage119.train import build,TRAIN,DEV
from .vit import load


def train(cache,weights,out):
    torch.set_num_threads(1)
    torch.manual_seed(120)
    stem,m=load(weights)
    x,i,y,s,e=build(stem,TRAIN,cache)
    u,j,t,_,_=build(stem,DEV,cache)
    if (len(x),len(i),int(y.sum()),len(j))!=(2378,2049,1311,211):raise ValueError('wrong split')
    log=dict(pages=len(x),edges=len(i),starts=int(y.sum()),dev_edges=len(j),epochs=[])
    init=m.last.attn.qkv.weight.detach().clone()
    opt=torch.optim.AdamW([dict(params=m.last.parameters(),lr=3e-5),dict(params=m.norm.parameters(),lr=3e-5),
                          dict(params=list(m.link.parameters())+list(m.side.parameters()),lr=.0007)],weight_decay=.03)
    best=float('inf')
    for epoch in range(8):
        m.train()
        total=0.
        for ids in torch.randperm(len(i)).split(48):
            sub,idx=torch.unique(i[ids],return_inverse=True)
            z,a,b=m(x[sub],idx)
            l=loss(z,y[ids])+.45*(loss(a,s[sub])+loss(b,e[sub]))
            opt.zero_grad(set_to_none=True)
            l.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(),3,error_if_nonfinite=True)
            opt.step()
            total+=len(ids)*l.item()
        with torch.no_grad():
            m.eval()
            z=m(u,j)[0]
            dev=float(loss(z,t))
            r=dict(epoch=epoch+1,train=total/len(i),dev=dev,over=int(((z>=0)&(t==0)).sum()),
                   miss=int(((z<0)&(t==1)).sum()),delta=float((m.last.attn.qkv.weight-init).norm()))
            log['epochs'].append(r)
            print(r,flush=True)
            if dev<best:
                best=dev
                log['selected']=r
                state=deepcopy(m.state_dict())
    out.mkdir(exist_ok=True,parents=True)
    with (out/'vit.pt').open('xb') as f:torch.save(state,f)
    with (out/'vit.json').open('x') as f:json.dump(log,f,indent=2)


if __name__=='__main__':
    train(*map(Path,sys.argv[1:]))
