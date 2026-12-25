"""Train on historical stages, use issuer-disjoint validation to select checkpoints."""
import sys,json
from collections import defaultdict
from pathlib import Path
import torch
from torch import nn
from .data import history,TRAIN,DEV
from .policy import R,title_vector,risk_vector,predict,signal,probabilities,revise

def dataset(path):
    result=[]
    from audit77 import development
    prior={(r['group'],r['packet']):r for r in development()[0]}
    seen=[set(),set()]
    with path.open() as stream:
        for line,(tag,v,i,s,g,r) in zip(stream,history(TRAIN+DEV),strict=True):
            a,b,c,x=json.loads(line)
            if (tag,v,i)!=(a,b,c) or len(x)!=len(r['z'])+1:
                raise ValueError('training input order')
            org=s['docs'][g[0]]['issuer'].replace(' ','')
            seen[tag in DEV].add(org)
            if tag=="76":
                r=prior[v,i]
            r.update(ink=x,prior77=r['new'])
            truth=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            for j,(y,base) in enumerate(zip(truth,r['prior77'],strict=True)):
                result.append((tag,v,org,r,j,base,y))
    if seen[0]&seen[1]:
        raise ValueError('issuer leakage')
    return result

def fit(train,val,seed,rank=False,epochs=70,fixed=False):
    torch.manual_seed(seed)
    def tensors(data):
        return (torch.tensor([list(a.values()) for a,_,_ in data],dtype=torch.float64),
                torch.tensor([b for _,b,_ in data],dtype=torch.float64),
                torch.tensor([c for _,_,c in data],dtype=torch.float64))
    x,y,w=tensors(train)
    v,z,u=tensors(val)
    mu=x.mean(0)
    sd=x.std(0).clamp_min(.035)
    x,v=[((t-mu)/sd).clamp(-4,4) for t in (x,v)]
    net=nn.Sequential(nn.Linear(x.size(1),16),nn.Tanh(),nn.Linear(16,1)).double()
    opt=torch.optim.AdamW(net.parameters(),lr=.014,weight_decay=.045)
    best=None
    log=[]
    for ep in range(1,epochs+1):
        opt.zero_grad()
        logits=net(x).flatten()
        loss=nn.functional.binary_cross_entropy_with_logits(logits,y,weight=w)
        if rank:
            # Pair erroneous proposals with correct flagged proposals.
            bad=logits[y==1]
            good=logits[y==0]
            loss=loss+.25*nn.functional.softplus(good[None,:]-bad[:,None]).mean()
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if ep%5 and ep!=epochs:
            continue
        with torch.no_grad():
            val_logits=net(v).flatten()
            bce=nn.functional.binary_cross_entropy_with_logits(val_logits,z,weight=u).item()
            log.append([ep,loss.item(),bce])
            if fixed or best is None or bce<best['loss']:
                best=dict(keys=list(train[0][0]),epoch=ep,loss=bce,mean=mu.tolist(),std=sd.tolist(),
                          layers=[[m.weight.tolist(),m.bias.tolist()] for m in (net[0],net[2])])
                expected=val_logits.sigmoid().tolist()
    diff=max(abs(a-predict(best,b[0])) for a,b in zip(expected,val,strict=True))
    if diff>1e-10:
        raise ArithmeticError('export mismatch')
    return best,dict(train=len(train),positive=int(y.sum()),dev=len(val),dev_positive=int(z.sum()),
                     best=best['epoch'],max_diff=diff,epochs=log)

def train(path):
    torch.set_num_threads(1)
    data=dataset(path)
    tr=[a for a in data if a[0] in TRAIN]
    dev=[a for a in data if a[0] in DEV]
    def examples(samples):
        return [(title_vector(r,i),y,.35 if signal(r,i) else 1.) for _,_,_,r,i,b,y in samples]
    title,run=fit(examples(tr),examples(dev),78)
    # Out-of-fold titles for rank training. Keep all variants of an issuer together.
    fold={org:i%4 for i,org in enumerate(sorted({a[2] for a in tr}))}
    def ranking(data,model):
        for tag,v,org,r,i,b,y in data:
            if b['review']:
                yield risk_vector(r,i,b,predict(model,title_vector(r,i))),int(y!=b['split']),1.
    train_rank=[]
    for k in range(4):
        fit_rows=[a for a in tr if fold[a[2]]!=k]
        held=[a for a in tr if fold[a[2]]==k]
        # Fixed epochs. Fold outcomes are never used to select a checkpoint.
        m,_=fit(examples(fit_rows),examples(fit_rows[:60]),178+k,epochs=25,fixed=True)
        train_rank.extend(ranking(held,m))
    rank,rr=fit(train_rank,list(ranking(dev,title)),278,rank=True)
    model=dict(title=title,rank=rank)
    packets=defaultdict(list)
    for tag,v,org,r,i,b,y in dev:
        if not i:
            r['heads']=probabilities(r,model)
            packets[tag,v].append((r,[]))
        packets[tag,v][-1][1].append(y)
    result=dict(title=run,rank=rr,issuers=[len(fold),len({a[2] for a in dev})])
    return model,result,packets

def score(packets,params,**kwargs):
    scores={}
    for (tag,v),items in packets.items():
        edges=[]
        for r,truth in items:
            for y,b,a,z in zip(truth,r['prior77'],revise(r,params,**kwargs),r['z'],strict=True):
                edges.append((a['priority'],-abs(z),a['review'],int(a['split']!=y),int(b['split']==y!=a['split'])))
        chosen=sorted([e for e in edges if e[2]],key=lambda a:a[:2],reverse=True)[:len(edges)//5]
        errors=sum(e[3] for e in edges)
        scores[tag+'_'+v]=[errors-sum(e[3] for e in chosen),errors,sum(e[4] for e in edges),sum(e[2] for e in edges)]
    return scores

def save(out,params):
    model,logs,batches=train(R/'ink.jsonl')
    model['params']=params
    for name,kw in [('base',dict(split=False,alerts=False,rank=False)),('rank',dict(split=False,alerts=False)),('full',{})]:
        logs[name]=score(batches,params,**kw)
    logs['grid']=[]
    for w in (0.,.5,1.,2.):
        for d in (0.,.5,1.):
            q=dict(params,weight=w,dispute=d)
            scores=score(batches,q,split=False,alerts=False)
            logs['grid'].append(dict(w=w,d=d,outside=sum(s[0] for s in scores.values())))
    logs['thresholds']=[]
    for t in (.65,.8,.9,.95,.97,.98,.99):
        scores=score(batches,dict(params,split=t))
        logs['thresholds'].append(dict(threshold=t,errors=sum(s[1] for s in scores.values()),
                                       lost=sum(s[2] for s in scores.values())))
    out.mkdir(exist_ok=True)
    for n,d in [('model',model),('training',logs)]:
        with (out/(n+'.json')).open('x') as f:
            print(json.dumps(d,indent=2),file=f)

if __name__=='__main__':
    save(Path(sys.argv[1]),dict(weight=1.,dispute=.5,alert=.65,split=.98))
