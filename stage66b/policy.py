"""Second pass, with two frozen visual models and explicit contradictions."""
from math import isfinite
from stage64.calibrate import prob
from stage66.policy import signal,vector as base,rank


def vector(z,h,n):
    w=h['weighted']
    if not isfinite(w) or not isfinite(z):
        raise ValueError('non-finite score')
    return base(z,h,n)+[max(-3.,min(3.,w/3)),float(h['scan']),float(h['heading']),
                         float(h['preview']),float(h['plan']),float(h['continued'])]


def propose(z,h,n,coeff):
    if not all(map(isfinite,coeff)):
        raise ValueError('non-finite weights')
    p=prob(sum(x*y for x,y in zip(vector(z,h,n),coeff,strict=True)))
    w=h['weighted']
    split,kind=signal(h)
    reasons=[]
    if (z>=0)!=(w>=0):
        reasons.append('model_conflict')
    if kind=='sparse_long' and h['heading']:
        reasons.append('suppressed_heading')
        if not h['plan'] and not h['continued']:
            split,kind=1,'standalone_heading'
    if kind=='unnumbered' and not h['close'] and not h['front']:
        if w<0 and (z<0 or h['preview']):
            split,kind=0,'possible_continuation'
        if h['plan'] or w<0 or h['repeat']:
            reasons.append('ambiguous_heading')
    if kind=='model':
        split=int(p>=.5)
        if h['heading'] or h['ref']:
            reasons.append('body_reference')
        if h['preview'] and not h['close'] and not h['heading']:
            split,kind=0,'after_title'
    if h['empty']:
        reasons.append('weak_text')
    if split!=int(z>=0) or split!=int(w>=0):
        reasons.append('cue_disagreement')
    if split!=int(p>=.5):
        reasons.append('probability_conflict')
    return dict(split=split,raw=prob(z),p=p,risk=1-p if split else p,reason=kind,flags=reasons)


def enrich(row):
    for z,w,h in zip(row['logits'],row['second'],row['hints'],strict=True):
        yield z,dict(h,weighted=w,scan=row['ocr']>0)


def decide(row,policy):
    out=[]
    for z,h in enrich(row):
        e=propose(z,h,len(row['logits'])+1,policy['coeff'])
        if e['risk']>=policy['threshold']:
            e['flags'].append('risk')
        hold=bool(e['flags'])
        out.append(dict(**e,review=hold,decision=None if hold else e['split']))
    return out


def anchored(row,items):
    """Optional stricter queue. A model score alone cannot release a page."""
    result=[]
    for h,e in zip(row['hints'],items,strict=True):
        positive=h['number'] or h['strict_number'] or h['front'] or (h['heading'] and h['close'])
        negative=h['back'] or h['same'] or h['continued']
        support=(positive and not negative) if e['split'] else (negative and not positive)
        if not support:
            e=dict(e,review=True,decision=None,flags=e['flags']+['anchor_required'])
        result.append(e)
    return result
