"""Estimate a class-balanced decision plane on development pairs only."""
from pathlib import Path
from statistics import mean
import json
import math
from .plan import R
from stage105.score_vlm import reference,read,index,measure,score,vote


def margin(x):
    top=dict(x['first'])
    if x.get('finite') is not True or score(x) is None:
        return None
    return math.log(top['Yes']/top['No'])


def vector(x,y):
    if x['pixels']!=y['pixels'] or y['mode']!='reverse' or x.get('mode','forward')!='forward':
        raise ValueError('different inputs')
    v=(margin(x),margin(y))
    return None if None in v else v


def fit(samples,labels):
    if len(samples)!=8 or any(v is None for v in samples.values()):
        raise ValueError('incomplete calibration')
    centres=[[mean(v[j] for k,v in samples.items() if labels[k]==t) for j in range(2)]
             for t in (0,1)]
    delta=[b-a for a,b in zip(*centres)]
    size=math.hypot(*delta)
    if size<1e-6:
        raise ValueError('no separation')
    return dict(midpoint=[mean(q) for q in zip(*centres)],direction=[d/size for d in delta],
                abstain=.0625)


def decision(model,v):
    if v is None:
        return 'UNKNOWN'
    d=sum((a-b)*w for a,b,w in zip(v,model['midpoint'],model['direction'],strict=True))
    if not math.isfinite(d) or abs(d)<=model['abstain']:
        return 'UNKNOWN'
    return 'START' if d>0 else 'CONTINUE'


def calibration():
    a=index(read(R.parent/'105/blind-vlm.jsonl'))
    b=index(read(R/'dev-vlm.jsonl'))
    if a.keys()!=b.keys():
        raise ValueError('missing reverse')
    pairs={k:vector(x,b[k]) for k,x in a.items()}
    truth=reference(R.parent/'105/external/boundaries.csv')
    model=fit(pairs,truth)
    return dict(model=model,dev=measure({k:decision(model,v) for k,v in pairs.items()},truth))


if __name__=='__main__':
    print(json.dumps(calibration(),indent=2))
