"""Calibrate exclusively on prior stage 66B. Exclude two diagnostic 66A examples."""
import json
from pathlib import Path
import numpy as np
from stage66b.plan import spec
from .policy import features,propose,decide

R=Path(__file__).resolve().parents[1]/'records/67'


def samples(stream):
    plan=spec()
    for row in stream:
        if row['source']!='66b':
            continue
        i=row['packet']
        truth=[int(j==0) for key in plan['packets'][i-1] for j in range(plan['docs'][key]['pages'])][1:]
        for z,w,h,k,y in zip(row['z'],row['w'],row['h'],row['k'],truth,strict=True):
            yield i,(z,w,h,k,row['ocr']>0),y


def fit(data):
    x=np.array([features(*inputs) for _,inputs,_ in data])
    y=np.array([y for _,_,y in data])
    center=np.zeros(x.shape[1]);center[1:3]=.5
    b=center.copy()
    for _ in range(20):
        p=1/(1+np.exp(-x@b))
        b-=np.linalg.solve((x.T*(p*(1-p)))@x+3*np.eye(len(b)),x.T@(p-y)+3*(b-center))
        b[1:3]=np.maximum(.05,b[1:3])
    return np.round(b,9).tolist()


def tune(stream):
    data=list(samples(stream))
    cv=[]
    for i in sorted(set(i for i,_,_ in data)):
        weights=fit([d for d in data if d[0]!=i])
        for j,args,y in data:
            if i==j:
                e=propose(*args,weights)
                cv.append((e['risk'],bool(e['flags']),int(e['split']!=y)))
    options=[]
    for margin in np.arange(1,501)/1000:
        passed=[wrong for risk,forced,wrong in cv if not forced and risk<margin]
        n=len(cv)-len(passed)
        options.append((max(0,n-int(.30*len(cv))),sum(passed),n,-float(margin)))
    over,silent,review,m=min(options)
    return dict(coeff=fit(data),threshold=-m,
                oof=dict(pairs=len(cv),wrong=sum(w for _,_,w in cv),unmarked=silent,review=review,excess=over))


if __name__=='__main__':
    stream=[json.loads(line) for line in (R/'dev.jsonl').read_text().splitlines()]
    policy=tune(stream)
    print(policy)
    for row,j in zip([r for r in stream if r['source']=='66'],[0,1],strict=True):
        print(row['packet'],decide(row,policy)[j],row['retry_pages'])
    (R/'policy.json').write_text(json.dumps(policy,indent=2)+'\n')
