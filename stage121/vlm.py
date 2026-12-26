"""Retain decoded decisions. A separate classifier may only fill strong, consistent abstentions."""
from pathlib import Path
from math import isfinite
import json,sys
from stage120.vlm import decide
from stage120.data import reference
from . import plan

THRESHOLD=.45


def resolve(row):
    initial=decide(row,'adapted_top')[2]
    if initial is not None:return initial
    if len(row['ridge'])!=2 or not all(map(isfinite,row['ridge'])):raise ValueError('bad ridge')
    if min(map(abs,row['ridge']))<THRESHOLD:return None
    return decide(row,'ridge')[2]


def cases():
    for v,i,s,g in plan.jobs():
        if v!='original':break
        for j,y in enumerate(reference(s,g),2):yield i,j,y


def counts(rows):
    out=dict(n=len(rows),starts=sum(r['truth'] for r in rows))
    for method in ('base_top','adapted_top','ridge','combined'):
        votes=[(r['truth'],resolve(r) if method=='combined' else decide(r,method)[2]) for r in rows]
        out[method]=dict(correct=sum(a==b for a,b in votes),wrong=sum(b is not None and a!=b for a,b in votes),
            hold=sum(b is None for _,b in votes),over=votes.count((0,1)),miss=votes.count((1,0)),
            correct_start=votes.count((1,1)),correct_continue=votes.count((0,0)))
    return out


def summarize(rows):
    if [(r['packet'],r['right'],r['truth']) for r in rows]!=list(cases()):raise ValueError('lost VLM inputs')
    groups={'all':counts(rows)}
    for key,pred in [('fresh',lambda i:i<=5),('related',lambda i:i>5)]:
        groups[key]=counts([r for r in rows if pred(r['packet'])])
    for i,issuer in enumerate(plan.spec()['issuers'],1):
        groups[issuer]=counts([r for r in rows if r['packet']==i])
    a,b=[groups['fresh'][k] for k in ['adapted_top','combined']]
    groups['fresh_pass']=b['correct']>a['correct'] and b['wrong']<=a['wrong']
    return groups


def evaluate(cache,model,dest):
    import torch
    from stage120 import lora,probe
    from stage120.plan import R
    torch.set_num_threads(1)
    load=lambda f:torch.load(f,map_location='cpu',weights_only=True)
    a,b=[load(cache/str(k)/'121.pt') for k in (0,1)]
    if not torch.equal(a['norm'],b['norm']) or not torch.equal(a['head'],b['head']) or a['ids']!=b['ids']:
        raise ValueError('incompatible runs')
    rows=a['rows']=sorted(a['rows']+b['rows'],key=lambda x:(x['packet'],x['right']))
    adapter=lora.Adapter().eval()
    adapter.load_state_dict(load(R/'adapter.pt'))
    def tokens(top):
        return ['AB'[a['ids'].index(k)] if k in a['ids'] else 'other' for k in top.tolist()]
    with torch.no_grad():
        delta=adapter(torch.stack([r['mlp'] for r in rows]))
        ridge=probe.predict(torch.stack([r['base'] for r in rows]),load(R/'probe.pt'))
        outputs=lora.replay(a,delta,lora.head(model))
        results=[]
        for r,(ab,top),w in zip(rows,outputs,ridge,strict=True):
            results.append(dict(packet=r['packet'],right=r['right'],base_top=tokens(r['top']),raw=r['raw'].tolist(),
                                adapted_top=tokens(top),adapted_bf16=ab.tolist(),ridge=w.tolist(),ms=r['ms']))
    for r,(i,j,y) in zip(results,cases(),strict=True):
        r.update(combined=resolve(r),truth=y)
    resp=dict(device=a['device'],dtype=a['dtype'],rows=results,scores=summarize(results))
    with (dest/'vlm.json').open('x') as f:json.dump(resp,f,indent=2,ensure_ascii=False)


if __name__=='__main__':evaluate(*map(Path,sys.argv[1:]))
