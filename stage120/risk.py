"""Predict mistakes of the fixed 119 proposal. Inputs contain no reference boundaries."""
from math import exp,isfinite
from functools import lru_cache
import json
from .plan import R


def features(r,vit,prior,h):
    y=r['split']
    if y not in (0,1) or len(vit)!=3:raise ValueError('bad inputs')
    mobile=[r[k] for k in ('prob','start','end')]
    vals=[r['score'],prior['p'],*mobile,*vit]
    if any(not 0<=p<=1 for p in vals+[r['risk'],prior['low'],prior['high']]):
        raise ValueError('bad probabilities')
    return [1.,float(y),r['risk'],float(r['protected']),float(r['old']!=y),
            float(r['flag']),prior['high']-prior['low'],abs(vit[0]-mobile[0]),
            *[abs(y-p) for p in vals],*[float(h[k]) for k in
             ('strict_number','title','close','back','empty','section','continued','heading')]]


def probability(x,w):
    z=sum(a*b for a,b in zip(x,w,strict=True))
    if not isfinite(z):raise ValueError('invalid risk')
    return 1/(1+exp(-max(-60,min(60,z))))


def eligible(r,prior):
    return (r['flag'] and not (prior['mandatory'] or r['protected'] or r['conflict'])
            and r['old']==r['split'] and not r['automatic_registration'])


@lru_cache(maxsize=1)
def model():
    return json.loads((R/'risk.json').read_bytes())


def review(items,signals,prior,headers,fit=None):
    fit=model() if fit is None else fit
    t=fit['threshold']
    if not 0<=t<=.10:raise ValueError('unsafe threshold')
    result=[]
    for r,v,p,h in zip(items,signals,prior,headers,strict=True):
        if r['automatic_registration'] is not False or p['right']!=r['right']:
            raise ValueError('inconsistent input')
        q=probability(features(r,v,p,h),fit['weights'])
        remove=eligible(r,p) and q<t
        keep=bool((r['flag'] and not remove) or p['mandatory'] or r['protected'] or r['conflict'] or r['old']!=r['split'])
        result.append(dict(**r,vit=int(v[0]>=.5),vit_prob=v[0],vit_start=v[1],vit_end=v[2],
                           risk120=round(q,8),mandatory=p['mandatory'],removed=remove,
                           flag120=keep,rank120=0))
    queue=sorted((x for x in result if x['flag120']),key=lambda x:(
        -x['risk120'] if fit['rerank'] else 0,x['rank'],x['right']))
    for rank,x in enumerate(queue,1):x['rank120']=rank
    for x in result:
        x.update(priority120=0<x['rank120']<=len(result)//5,overflow120=x['rank120']>len(result)//5)
    return result
