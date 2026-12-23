"""Combine a frozen ViT-GRU with page cues. Does not use truth or file names."""
from math import isfinite
from stage64.calibrate import prob


def signal(h):
    if h['back']:
        return 0,'back'
    if h['same']:
        return 0,'same_number'
    if h['number'] or h['strict_number']:
        return 1,'number'
    if h['plan'] and h['preview'] and not h['front']:
        return 0,'plan_continuation'
    if h['sparse'] and not h['front'] and not h['close']:
        return 0,'sparse_long'
    if h['continued']:
        return 0,'body'
    if h['heading'] and not h['repeat']:
        return 1,'unnumbered'
    if h['front']:
        return 1,'front'
    return None,'model'


def vector(z,h,n):
    hint,kind=signal(h)
    return [1.,max(-3.,min(3.,z/3)),float(kind=='number'),float(kind=='unnumbered'),
            float(hint==0),float(h['close']),float(h['repeat']),float(n>=8)]


def predict(z,h,n,coeff):
    if not isfinite(z) or not all(map(isfinite,coeff)):
        raise ValueError('non-finite score')
    return prob(sum(x*w for x,w in zip(vector(z,h,n),coeff,strict=True)))


def propose(z,h,n,coeff):
    p=predict(z,h,n,coeff)
    hint,kind=signal(h)
    split=int(z>=0) if hint is None else hint
    conflict=hint is not None and split!=int(z>=0)
    risk=1-p if split else p
    reasons=[]
    if kind=='unnumbered' and h['plan'] and not h['close']:
        reasons.append('ambiguous_plan')
    if h['ref'] and kind=='model':
        reasons.append('body_reference')
    if h['empty']:
        reasons.append('weak_text')
    if conflict:
        reasons.append('model_conflict')
    if h['heading'] and split==0 and kind=='model':
        reasons.append('ambiguous_heading')
    if split!=int(p>=.5):
        reasons.append('probability_conflict')
    return dict(split=split,raw=prob(z),p=p,risk=risk,reason=kind,flags=reasons)


def decide(row,policy):
    n=len(row['logits'])+1
    result=[]
    for z,h in zip(row['logits'],row['hints'],strict=True):
        y=propose(z,h,n,policy['coeff'])
        if y['risk']>=policy['threshold']:
            y['flags'].append('risk')
        hold=bool(y['flags'])
        result.append(dict(**y,review=hold,decision=None if hold else y['split']))
    return result


def rank(item):
    """Blind, fixed priority for the matched-size counterfactual."""
    return (int('weak_text' in item['flags']),int(item['review']),
            int('model_conflict' in item['flags']),item['risk'])
