"""Whole-issuer cross-fitting. Only stage 66A reference labels may enter the fit."""
from pathlib import Path
import json
import sys
import numpy as np
from audit60 import rows,measure
from stage66.plan import spec,R as PRIOR
from stage65.plan import R as MODEL
from .policy import enrich
from .policy import vector,propose,decide
from .plan import R


def samples(stream):
    s=spec()
    for r in stream:
        i=r['packet']
        g=s['packets'][i-1]
        y=[int(j==0) for k in g for j in range(s['docs'][k]['pages'])][1:]
        for (z,h),target in zip(enrich(r),y,strict=True):
            yield (i,z,h,len(y)+1,target)


def fit(data):
    x=np.array([vector(z,h,n) for i,z,h,n,y in data])
    truth=np.array([y for i,z,h,n,y in data])
    # Shrink coefficients towards a temperature-scaled model, not a new prior.
    prior=np.zeros(x.shape[1])
    prior[1]=prior[8]=.5
    beta=prior.copy()
    for _ in range(25):
        p=1./(1.+np.exp(-x@beta))
        jac=x.T@(p-truth)+2*(beta-prior)
        hess=(x.T*(p*(1-p)))@x+2*np.eye(len(beta))
        beta-=np.linalg.solve(hess,jac)
        beta[1]=max(.05,beta[1])
    return np.round(beta,9).tolist()


def tune(stream):
    data=list(samples(stream))
    scores=[]
    for i in sorted({d[0] for d in data}):
        coeff=fit([d for d in data if d[0]!=i])
        for j,z,h,n,y in data:
            if j==i:
                row=propose(z,h,n,coeff)
                scores.append((row['risk'],bool(row['flags']),int(row['split']!=y)))
    candidates=[]
    for margin in [i/1000 for i in range(1,501)]:
        passed=[e for p,hold,e in scores if not hold and p<margin]
        held=len(scores)-len(passed)
        if held<=.30*len(scores):
            candidates.append((sum(passed),held,-margin))
    if not candidates:
        raise ValueError('mandatory holds exceed development budget')
    silent,held,neg=min(candidates)
    return dict(second=json.loads((MODEL/"training.json").read_bytes())["variants"]["sequence"]["digest"],digest=json.loads((MODEL/'training.json').read_bytes())['variants']['uniform']['digest'],coeff=fit(data),threshold=-neg,oof=dict(n=len(scores),review=held,
                unflagged=silent,errors=sum(e for _,_,e in scores)))


def replay(stream,policy):
    s=spec()
    old=rows(PRIOR/'candidate.jsonl')
    baseline={(r['variant'],r['packet']):r for r in old}
    report=[]
    for r in stream:
        i=r['packet']
        docs=[dict(key=k,**s['docs'][k]) for k in s['packets'][i-1]]
        previous=baseline[(r['variant'],i)]['outputs']
        y=decide(r,policy)
        _,d=measure(docs,previous)
        for k in d['missed']+d['extra']:
            if not previous[k-2]['review']:
                a=y[k-2]
                report.append(dict(variant=r['variant'],packet=i,right=k,
                                   fixed=a['split']!=previous[k-2]['split'],
                                   review=a['review'],reason=a['reason'],flags=a['flags']))
    return report


def development():
    return [dict(b,second=a['logits']) for a,b in zip(rows(PRIOR/'prior.jsonl'),rows(PRIOR/'candidate.jsonl'),strict=True)
            if b['variant'] in ('original','jpeg')]


if __name__=='__main__':
    stream=development()
    out=R
    out.mkdir(exist_ok=True)
    policy=tune(stream)
    print(policy)
    for name,record in [('policy',policy),('regression',replay(stream,policy))]:
        (out/(name+'.json')).write_text(json.dumps(record,indent=2)+'\n')
