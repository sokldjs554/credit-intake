"""Rank-four update for Qwen's last down_proj on the final prompt token."""
from pathlib import Path
from copy import deepcopy
import json,sys,torch
from torch import nn
from torch.nn import functional as F
from . import probe
from .vlm import keys,score
from .cache_vlm import TRAIN


class Adapter(nn.Module):
    def __init__(self,din=11008,dout=2048,rank=4):
        super().__init__()
        self.A=nn.Linear(din,rank,bias=False)
        self.B=nn.Linear(rank,dout,bias=False)
        nn.init.zeros_(self.B.weight)

    def forward(self,x):
        return self.B(self.A(x))


def read(cache,name):
    data=torch.load(cache/(name+'.pt'),map_location='cpu',weights_only=True)
    rows=data.pop('rows')
    if [(r['packet'],r['right']) for r in rows]!=[(i,j) for i,j,t in keys(name)]:
        raise ValueError('missing cache')
    return dict(**data,rows=rows,x=torch.stack([r['mlp'] for r in rows]),
                h=torch.stack([r['base'] for r in rows]),y=torch.Tensor([y for i,j,y in keys(name)]))


def logits(data,model=None):
    h=data['h']
    if model is not None:h=h+model(data['x'])
    z=h*torch.rsqrt(h.square().mean(-1,keepdim=True)+data['eps'])
    return F.linear(z*data['norm'],data['head'])


def objective(pred,y):
    # A means start only on the first prompt. The second option mapping is inverted.
    z=pred[...,0]-pred[...,1]
    margins=z*torch.tensor([1.,-1.])
    return F.binary_cross_entropy_with_logits(margins,y[:,None].expand_as(z))


def train(cache,dest):
    torch.set_num_threads(1)
    torch.manual_seed(120)
    data=[read(cache,k) for k in TRAIN]
    dev=read(cache,'119')
    for d in data:
        if any(not torch.equal(d[k],dev[k]) for k in ['norm','head']) or d['ids']!=dev['ids']:
            raise ValueError('different base checkpoints')
    train=dict(data[0])
    for k in ['x','h','y']:train[k]=torch.cat([d[k] for d in data])
    model=Adapter()
    opt=torch.optim.AdamW(model.parameters(),lr=.0007,weight_decay=.05)
    history=[]
    best=float('inf')
    for step in range(81):
        loss=objective(logits(train,model),train['y'])
        with torch.no_grad():
            val=float(objective(logits(dev,model),dev['y']))
            history.append(dict(step=step,train=loss.item(),dev=val,delta_norm=float(model.B.weight.norm())))
            if step and val<best:
                best=val
                state=deepcopy(model.state_dict())
                selected=step
        if step==80:break
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step()
    model.load_state_dict(state)
    result=dict(train_sources=TRAIN,train=len(train['y']),starts=int(train['y'].sum()),dev=len(dev['y']),
                selected=selected,history=history,rank=4,trainable=sum(p.numel() for p in model.parameters()))
    dest.mkdir(exist_ok=True,parents=True)
    with (dest/'adapter.pt').open('xb') as f:torch.save(state,f)
    with (dest/'lora.json').open('x') as f:json.dump(result,f,indent=2)
    with (dest/'probe.pt').open('xb') as f:torch.save(probe.fit(train['h'],train['y']),f)
    print(history[0],history[selected])


def head(model):
    from safetensors import safe_open
    name='model.embed_tokens.weight'
    idx=json.loads((model/'model.safetensors.index.json').read_bytes())
    if not json.loads((model/'config.json').read_bytes())['tie_word_embeddings']:
        raise ValueError('requires tied LM head')
    with safe_open(model/idx['weight_map'][name],framework='pt') as f:return f.get_tensor(name)


def replay(data,delta,W):
    # Reconstruct last projection, residual, RMSNorm and all vocabulary logits in BF16.
    # Batch of two as in the actual input. Verify ordinary forward matches before scoring.
    for r,d in zip(data['rows'],delta,strict=True):
        b=torch.bfloat16
        def full(change):
            hidden=r['residual'].to(b)+(r['projected'].to(b)+change.to(b))
            if not change.count_nonzero() and not torch.equal(hidden.float(),r['base']):
                raise ValueError('bad residual')
            x=hidden.float()
            x=x*torch.rsqrt(x.square().mean(-1,keepdim=True)+data['eps'])
            y=F.linear(x.to(b)*data['norm'].to(b),W)
            return y[:,data['ids']].float(),y.argmax(1)
        raw,top=full(torch.zeros_like(d))
        if not torch.equal(raw,r['raw']) or not torch.equal(top,r['top']):
            raise ValueError('base vocabulary replay mismatch')
        yield full(d)


@torch.no_grad()
def evaluate(cache,dest,model):
    torch.set_num_threads(1)
    m=Adapter()
    m.load_state_dict(torch.load(dest/'adapter.pt',weights_only=True,map_location='cpu'))
    results={}
    for name in ('119','120'):
        data=read(cache,name)
        def decode(ids):
            return ['AB'[data['ids'].index(t)] if t in data['ids'] else 'other' for t in ids.tolist()]
        rows=[]
        ridge=probe.predict(data['h'],torch.load(dest/'probe.pt',weights_only=True,map_location='cpu'))
        a=logits(data)
        out=logits(data,m)
        for k,(r,y) in enumerate(zip(data['rows'],data['y'],strict=True)):
            rows.append(dict(packet=r['packet'],right=r['right'],truth=int(y),ms=r['ms'],ridge=ridge[k].tolist(),base_top=decode(r['top']),
                             raw=r['raw'].tolist(),control=a[k].tolist(),adapter=out[k].tolist()))
        if name=='120':
            for z,(ab,top) in zip(rows,replay(data,m(data['x']),head(model)),strict=True):
                z.update(adapted_top=decode(top),adapted_bf16=ab.tolist())
        results[name]=dict(device=data['device'],dtype=data['dtype'],rows=rows,scores=score(rows,name))
        print(name,results[name]['scores'])
    with (dest/'vlm.json').open('x') as f:json.dump(results,f,indent=2)


if __name__=='__main__':
    {'train':train,'test':evaluate}[sys.argv[1]](*map(Path,sys.argv[2:]))
