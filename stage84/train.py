"""Choose weights by development log loss. Fit one temperature on separate institutions."""
import json,math,sys,hashlib,torch
from torch import nn
from .data import R,features,examples,TRAIN,TUNE,CAL,DEV

def network(d):
    return nn.Sequential(nn.Linear(d,32),nn.ReLU(),nn.Linear(32,16),nn.ReLU(),nn.Linear(16,1))

def matrices():
    import numpy as np
    subsets={};names=None
    for tag,r,y in examples(TRAIN+TUNE+CAL+DEV):
        for i,t in enumerate(y):
            row=features(r,i)
            if names is None:names=list(row)
            if names!=list(row):raise ValueError('layout')
            subsets.setdefault(tag,[]).append((list(row.values()),t,r['window'][i]['context']))
    def stack(tags):
        x,y,p=zip(*(v for tag in tags for v in subsets[tag]))
        return torch.tensor(x),torch.tensor(y,dtype=torch.float32)[:,None],torch.tensor(p)[:,None]
    return names,[stack(tags) for tags in (TRAIN,TUNE,CAL,DEV)]

def stats(p,y):
    p=p.detach().flatten().double().clamp(1.e-8,1-1.e-8)
    y=y.flatten().double()
    ece=0.
    for k in range(10):
        selected=(p*10).long()==k
        ece+=float((p[selected]-y[selected]).sum().abs())/len(y)
    return dict(n=len(y),wrong=int(((p>=.5)!=y).sum()),brier=float(((p-y)**2).mean()),
                ece=ece,bce=float(nn.functional.binary_cross_entropy(p,y)))

def train(out):
    torch.set_num_threads(1)
    torch.manual_seed(88)
    torch.use_deterministic_algorithms(True)
    names,groups=matrices()
    x,y,_=groups[0];mu=x.mean(0);sd=x.std(0).clamp_min(.04)
    def norm(a):return ((a-mu)/sd).clamp(-4,4)
    model=network(len(names))
    opt=torch.optim.AdamW(model.parameters(),lr=.006,weight_decay=.04)
    loss=nn.BCEWithLogitsLoss()
    trace=[];best=math.inf
    for epoch in range(1,121):
        opt.zero_grad()
        l=loss(model(norm(x)),y)
        l.backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            v=float(loss(model(norm(groups[1][0])),groups[1][1]))
        trace.append([epoch,float(l.detach()),v])
        if v<best:
            best,chosen=v,epoch
            state={k:w.detach().clone() for k,w in model.state_dict().items()}
    model.load_state_dict(state);model.eval()
    with torch.no_grad():
        z=model(norm(groups[2][0]))
        temp=min([i/100 for i in range(50,301)],key=lambda t:float(loss(z/t,groups[2][1])))
        metrics={}
        for group,(a,t,p) in zip(['train','selection','calibration','development'],groups):
            q=model(norm(a))
            metrics[group]=dict(context=stats(p,t),raw=stats(q.sigmoid(),t),calibrated=stats((q/temp).sigmoid(),t))
    # Fold fixed normalization constants into the export wrapper, retain clipping.
    record=dict(features=names,mean=mu.tolist(),scale=sd.tolist(),temperature=temp,
                state={k:a.tolist() for k,a in state.items()})
    out.mkdir(exist_ok=True,parents=True)
    (out/'network.json').write_text(json.dumps(record,separators=(',',':'))+'\n')
    (out/'learning.json').write_text(json.dumps(dict(seed=88,epoch=chosen,temperature=temp,
       metrics=metrics,trace=trace),indent=2)+'\n')
    print(len(names),chosen,temp,metrics['development'])

def load():
    from .data import R
    d=json.loads((R/'84/network.json').read_bytes())
    net=network(len(d['features']))
    net.load_state_dict({k:torch.tensor(v) for k,v in d['state'].items()})
    class Head(nn.Module):
        def __init__(self):
            super().__init__()
            self.net=net
            self.register_buffer('mu',torch.tensor(d['mean']))
            self.register_buffer('scale',torch.tensor(d['scale']))
        def forward(self,x):
            return self.net(((x-self.mu)/self.scale).clamp(-4,4))/d['temperature']
    return Head().eval()

if __name__=='__main__':
    from pathlib import Path
    train(Path(sys.argv[1]) if len(sys.argv)>1 else R/'84')
