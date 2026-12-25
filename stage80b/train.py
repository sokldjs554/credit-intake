"""Penalized logistic regression on previous proposal errors, without page identity."""
from pathlib import Path
import json,sys
import numpy as np
from stage79.plan import jobs as j79
from stage79b.plan import jobs as j79b
from stage80.plan import jobs as j80
from .risk import vector

def fit():
    root=Path(__file__).resolve().parents[1]/'records'
    inputs=[]
    targets=[]
    groups={}
    for tag,jobs in [('79',j79),('79b',j79b),('80',j80)]:
        start=len(inputs)
        with (root/tag/'output.jsonl').open() as f:
            for r,(v,n,s,g) in zip(map(json.loads,f),jobs(),strict=True):
                if (v,n)!=(r['group'],r['packet']):
                    raise ValueError('wrong training order')
                if v=='repeat':
                    continue
                edges=np.cumsum([s['docs'][k]['pages'] for k in g])[:-1]
                for i,e in enumerate(r['new']):
                    x=vector(r,i)
                    inputs.append([1,*x.values()])
                    targets.append(int(e['split']!=(i+1 in edges)))
        groups[tag]=dict(n=len(inputs)-start,errors=sum(targets[start:]))
    X=np.array(inputs,dtype='float64')
    y=np.array(targets)
    w=np.zeros(X.shape[1])
    penalty=np.eye(len(w))*5
    penalty[0,0]=0
    for _ in range(18):
        p=1/(1+np.exp(-X@w))
        H=(X.T*(p*(1-p)))@X+penalty
        w-=np.linalg.solve(H,X.T@(p-y)+penalty@w)
    return dict(keys=list(x),bias=float(w[0]),coef=w[1:].tolist(),groups=groups)

if __name__=='__main__':
    result=fit()
    with Path(sys.argv[1]).open('x') as out:
        print(json.dumps(result,indent=2),file=out)
    print(result['groups'])
