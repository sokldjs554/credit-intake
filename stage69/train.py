"""Fit an L2-regularized boundary logit. Each source edge receives total weight one."""
import json,sys
from pathlib import Path
import torch
from torch.nn.functional import binary_cross_entropy_with_logits
from .policy import vector

ROOT=Path(__file__).resolve().parents[1]/'records'
def samples(path):
    cache={(s,i,v):f for s,i,v,f in map(json.loads,path.read_text().splitlines())}
    for stage,filename in [('67','new'),('68','output'),('68b','output')]:
        plan=json.loads((ROOT/stage/'plan.json').read_bytes())
        for r in map(json.loads,(ROOT/stage/(filename+'.jsonl')).read_text().splitlines()):
            i,v=r['packet'],r['group']
            if v not in ('original','reordered','jpeg'):
                continue
            g=plan['packets'][i-1]
            if v=='reordered':
                g=g[1:]+g[:1]
            f=cache[stage,i,v]
            labels=sum(([1]+[0]*(plan['docs'][k]['pages']-1) for k in g),[])[1:]
            if len(f)!=len(labels) or len(f)!=len(r['z']):
                raise ValueError('alignment')
            yield stage,labels,dict(r,features=f),1/(3 if len(g)>1 else 2)

def fit(rows,visual):
    names=[k for k in rows[0][0] if visual or not k.startswith('v_')]
    x=torch.tensor([[d[n] for n in names] for d,_,_ in rows],dtype=torch.float64)
    y=torch.tensor([t for _,t,_ in rows],dtype=x.dtype)
    weights=torch.tensor([w for _,_,w in rows],dtype=x.dtype)
    mean=x.mean(0)
    std=x.std(0).clamp_min(.001)
    x=((x-mean)/std).clamp(-4,4)
    model=torch.nn.Linear(x.size(1),1,dtype=x.dtype)
    opt=torch.optim.LBFGS(model.parameters(),max_iter=120,line_search_fn='strong_wolfe')
    def closure():
        opt.zero_grad()
        loss=binary_cross_entropy_with_logits(model(x).flatten(),y,weight=weights,reduction='sum')+2*model.weight.square().sum()
        loss.backward()
        return loss
    opt.step(closure)
    return dict(bias=model.bias.item(),coefficients=dict(zip(names,zip(mean.tolist(),std.tolist(),model.weight[0].tolist()))))

def train(path,out):
    torch.manual_seed(690)
    torch.set_num_threads(1)
    rows=[]
    for s,truth,r,wt in samples(path):
        if s=='68b':
            continue
        for i,y in enumerate(truth):
            rows.append((vector(r['z'][i],r['h'][i],r['k'][i],r['features'][i]),y,wt))
    models=dict(observations=len(rows),positive=sum(y for _,y,_ in rows),
                base=fit(rows,False),layout=fit(rows,True))
    with out.open('x') as f:
        json.dump(models,f,indent=2)
if __name__=='__main__':
    train(*map(Path,sys.argv[1:]))
