"""Fit neural boundary classifiers without using any stage 79 labels."""
from pathlib import Path
from collections import defaultdict
import json,sys
import torch
from stage78.train import fit
from stage78.policy import signal,load as load78
from .data import history,TRAIN,DEV
from .policy import vector,scores,revise,R,strong

def dataset(path):
    from audit78 import development
    prior={(tag,r['group'],r['packet']):r for tag in DEV[:2] for r in development(tag)[0]}
    seen=[set(),set()]
    packets=defaultdict(list)
    with path.open() as stream:
        for line,(tag,v,i,s,g,r) in zip(stream,history(TRAIN+DEV),strict=True):
            a,b,c,x=json.loads(line)
            if (tag,v,i)!=(a,b,c) or len(x)!=len(r['z'])+1:
                raise ValueError('training input order')
            org=s['docs'][g[0]]['issuer'].replace(' ','')
            seen[tag in DEV].add(org)
            r=prior.get((tag,v,i),r)
            r.update(visual=x,prior78=r['new'])
            if tag in TRAIN:
                # Only the aligned representation is used during training.
                r['ink']=[item['ink'] for item in x]
            truth=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            packets[tag,v].append((r,truth))
    if seen[0]&seen[1]:
        raise ValueError('issuer leakage')
    return packets,list(map(len,seen))

def examples(packets,subset,neighbors):
    return [(vector(r,j,True,neighbors),y,.35 if signal(r,j) else 1.)
            for (tag,v),batch in packets.items() if tag in subset
            for r,truth in batch for j,y in enumerate(truth)]

def metric(packets,params,divisor=5,**kw):
    result={}
    for (tag,v),batch in packets.items():
        if tag not in DEV:
            continue
        edges=[]
        for r,truth in batch:
            seq=revise(r,params,**kw)
            for y,a,b,z in zip(truth,seq,r['prior78'],r['z'],strict=True):
                edges.append((a['priority'],-abs(z),a['review'],a['split']!=y,b['split']==y!=a['split']))
        selected=sorted([e for e in edges if e[2]],key=lambda e:e[:2],reverse=True)[:len(edges)//divisor]
        errors=sum(e[3] for e in edges)
        result[tag+'_'+v]=[errors-sum(e[3] for e in selected),errors,sum(e[4] for e in edges),
                             sum(e[2] for e in edges),sum(e[3] and not e[2] for e in edges)]
    return result

def train(path):
    torch.set_num_threads(1)
    packets,orgs=dataset(path)
    logs=dict(issuers=orgs)
    model={'title':load78()['title']}
    for name,neighbors,seed in [('single',False,179),('window',True,79)]:
        model[name],logs[name]=fit(examples(packets,TRAIN,neighbors),examples(packets,DEV,neighbors),seed)
    for (tag,v),batch in packets.items():
        if tag in DEV:
            for r,y in batch:
                r['window']=scores(r,model)
    return model,logs,packets

def grid(logs,packets):
    logs['grid']=[]
    for w in (0.,.25,.5,1.,2.):
        for bonus in (0.,.25,.5,1.):
            for threshold in (.65,.85,.95,.99):
                params=dict(weight=w,bold=bonus,alert=threshold,split=.95)
                results=metric(packets,params)
                logs['grid'].append(dict(params=params,p10=sum(e[0] for e in metric(packets,params,10).values()),totals=[sum(k) for k in zip(*results.values())],
                    dev78=[v[0] for k,v in results.items() if k.startswith('78')]))
    logs['thresholds']=[]
    for t in (.90,.95,.98,.99,.995,.999,1.):
        totals=metric(packets,dict(weight=0.,bold=0.,alert=.85,split=t))
        logs['thresholds'].append([t,*[sum(k) for k in zip(*totals.values())]])

def save(out,params):
    model,logs,packets=train(R/'visual.jsonl')
    grid(logs,packets)
    model['params']=params
    logs['before']=metric(packets,params,rank=False,split=False,alerts=False)
    logs['after']=metric(packets,params)
    out.mkdir(exist_ok=True)
    for name,d in [('model',model),('training',logs)]:
        with (out/(name+'.json')).open('x') as f:
            print(json.dumps(d,indent=2),file=f)

if __name__=='__main__':
    save(Path(sys.argv[1]),dict(weight=.25,bold=0.,alert=.85,split=.95))
