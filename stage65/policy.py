"""Calibration is fitted on separate issuers. No free intercept shift."""
from math import isfinite
from stage64.calibrate import prob,metrics


def band(n):
    return 'long' if n>=8 else 'short'


def temperature(data):
    # Constrain slope to preserve the side of the 0.5 boundary.
    return min([i/20 for i in range(2,41)], key=lambda a:
               sum((prob(a*z)-y)**2 for z,y in data)+.5*(a-1)**2)


def fit(packets):
    policy={}
    for key in ('short','long'):
        data=[(z,y) for values,truth in packets if band(len(values)+1)==key
              for z,y in zip(values,truth,strict=True)]
        if {y for _,y in data}!={0,1}:
            raise ValueError('both classes required')
        a=temperature(data)
        pairs=[(prob(a*z),y) for z,y in data]
        margins=sorted(abs(p-.5) for p,_ in pairs)
        policy[key]=dict(slope=a,margin=margins[int(.25*len(data))],n=len(data),
                         raw=metrics([(prob(z),y) for z,y in data]),after=metrics(pairs))
    return policy


def propose(values,policy):
    params=policy[band(len(values)+1)]
    out=[]
    for z in values:
        if not isfinite(z):
            raise ValueError('non-finite logit')
        p=prob(z*params['slope'])
        flag=abs(p-.5)<params['margin']
        out.append(dict(split=int(p>=.5),p=p,raw=prob(z),review=flag,
                        decision=None if flag else int(p>=.5)))
    return out


def guard(items,signals):
    """Prefer explicit back sides, continuations and numbered forms. Route conflicts."""
    out=[]
    for item,s in zip(items,signals,strict=True):
        hint=None
        reason='model'
        if s['back'] or s['same']:
            hint=0
            reason='back' if s['back'] else 'repeat_number'
        elif s['number']:
            hint=1
            reason='numbered_form'
        elif s['continued']:
            hint=0
            reason='continuation'
        elif s['title'] and s['signed'] and not s['repeat']:
            hint=1
            reason='title_after_signature'
        split=item['split'] if hint is None else hint
        conflict=split!=item['split']
        review=conflict or (item['review'] and hint is None)
        out.append(dict(**{k:item[k] for k in ('p','raw')},split=split,review=review,
                        reason=reason,conflict=conflict,decision=None if review else split))
    return out
