"""Score real inputs without using issuer, variant, absolute page or labels."""
import json
from functools import lru_cache
from math import isfinite, exp
from .plan import R


@lru_cache(maxsize=1)
def weights():
    return json.loads((R/'calibration.json').read_bytes())['weights']


def features(v,x,row,j):
    h=row['h'][j]
    b=row['safe'][j]
    w=row['window'][j]
    vals=[v['prob'],v['start'],v['end'],x['p'],b['start'],w['single'],w['context']]
    if any(not 0<=k<=1 for k in vals):raise ValueError('invalid evidence')
    return [1.]+[2*k-1 for k in vals]+[float(h[k]) for k in
        ('strict_number','title','prev_title','heading','close','continued','back','signed','preview','plan','section')]


def fuse(v,x,row,j):
    z=sum(w*f for w,f in zip(weights(),features(v,x,row,j),strict=True))
    if not isfinite(z):raise ValueError('invalid weights')
    return 1/(1+exp(-z))


def route(scores,row,prior,*,transfer=True):
    if len(scores)!=len(prior) or len(prior)!=len(row['safe']):
        raise ValueError('incomplete evidence')
    result=[]
    for j,(v,x) in enumerate(zip(scores,prior)):
        old=x['old']
        if (x['right']!=j+2 or x['packet']!=row['packet'] or x['automatic_registration'] is not False
            or old not in (0,1) or not 0<=x['risk']<=1):
            raise ValueError('invalid candidate')
        p=fuse(v,x,row,j)
        h=row['h'][j]
        f=x['before_flag']
        sign=row['signs'][j+1]
        raw=v['prob']
        start=v['start']
        end=v['end']
        cue=v['serial'] or h['strict_number']
        title=v['standalone'] or h['title']
        close=v['closing'] or h['close']
        inside=v['inside'] or h['back'] or sign['reverse']
        guard=inside or (h['continued'] and not cue)
        change=old
        reason='keep'
        if not old and not guard:
            if cue and (title or close or (transfer and start>=.7 and raw>=.6)):
                change,reason=1,'number'
            elif v['standalone'] and v['closing']:
                change,reason=1,'signed_title'
            elif transfer and not h['preview'] and (v['standalone'] or close) and raw>=.70 and start>=.78:
                change,reason=1,'visual_restart'
        elif old and not cue:
            if inside and not v['standalone']:
                change,reason=0,'inside'
            elif transfer and f and p<=.12 and raw<=.65 and end<=.55 and not close and not v['standalone']:
                change,reason=0,'visual_continue'
        modified=change!=old
        conflict=bool(transfer and ((old and p<=.15 and raw<=.50) or
                       (not old and p>=.8 and raw>=.85)))
        stable=(old and p>=.92 and x['low']>=.85 and raw>=.9 and start>=.75 and
                (cue or close) and not guard) or (
                not old and p<=.12 and x['high']<=.25 and raw<=.50 and
                not (cue or title or close or sign['sparse'] or h['empty']))
        release=bool(transfer and stable and f and not modified and not conflict and
                     not x['protected'] and not x['mandatory'] and x['risk']<.20)
        flag=bool(x['protected'] or modified or conflict or (f and not release))
        result.append(dict(right=j+2,old=old,net=int(raw>=.5),fused=int(p>=.5),
                       split=change,reason=reason,prob=raw,start=start,end=end,
                       score=round(p,6),risk=x['risk'],flag=flag,before_flag=f,
                       release=release,conflict=conflict,protected=x['protected'],
                       old_priority=x['old_priority'],automatic_registration=False))
    q=sorted([x for x in result if x['flag']],key=lambda x:(
        not x['old_priority'],x['old']==x['split'],not x['protected'],not x['conflict'],-x['risk'],x['right']))
    for n,x in enumerate(q,1):x['rank']=n
    for x in result:
        x.setdefault('rank',0)
        x.update(priority=0<x['rank']<=len(result)//5,overflow=x['rank']>len(result)//5)
    return result
