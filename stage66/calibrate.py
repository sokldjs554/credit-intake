"""Whole-issuer cross-fitting. Only stage 65 reference labels may enter the fit."""
from pathlib import Path
import json
import sys
import numpy as np
from audit60 import rows,measure
from stage65.plan import spec,R as PRIOR
from stage65.policy import guard,propose as old_policy
from .policy import vector,propose,decide
from .plan import R


def samples(stream):
    s=spec()
    for r in stream:
        i=r['packet']
        g=s['packets'][i-1]
        y=[int(j==0) for k in g for j in range(s['docs'][k]['pages'])][1:]
        for z,h,target in zip(r['logits'],r['hints'],y,strict=True):
            yield (i,z,h,len(y)+1,target)


def fit(data):
    x=np.array([vector(z,h,n) for i,z,h,n,y in data])
    truth=np.array([y for i,z,h,n,y in data])
    # Shrink coefficients towards a temperature-scaled model, not a new prior.
    prior=np.array([0.,1.,0.,0.,0.,0.,0.,0.])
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
        if held<=.25*len(scores):
            candidates.append((sum(passed),held,-margin))
    if not candidates:
        raise ValueError('mandatory holds exceed development budget')
    silent,held,neg=min(candidates)
    return dict(digest=json.loads((PRIOR/'training.json').read_bytes())['variants']['uniform']['digest'],coeff=fit(data),threshold=-neg,oof=dict(n=len(scores),review=held,
                unflagged=silent,errors=sum(e for _,_,e in scores)))


def replay(stream,policy):
    s=spec()
    old=rows(PRIOR/'sequence.jsonl')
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


if __name__=='__main__':
    stream=rows(Path(sys.argv[1]))
    out=Path(sys.argv[2])
    out.mkdir(exist_ok=True)
    policy=tune(stream)
    print(policy)
    for name,record in [('policy',policy),('regression',replay(stream,policy))]:
        (out/(name+'.json')).write_text(json.dumps(record,indent=2)+'\n')
