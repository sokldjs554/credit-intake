"""Decisions depend only on the visible pair and the two network scores."""
from math import isfinite
from stage64.calibrate import prob


def hint(h):
    if h['back'] or h['same']:
        return -1
    if h['number'] or h['strict_number'] or h['front']:
        return 1
    if h['section'] or h['continued'] or (h['plan'] and h['preview'] and not h['close']):
        return -1
    if h['heading'] and not h['repeat'] and (not h['plan'] or h['close']):
        return 1
    return 0


def uncertain(z,h):
    return abs(z)<1.8 or h['empty'] or z*hint(h)<0 or (h['repeat'] and h['heading'])


def reread(z,h):
    return uncertain(z,h) or (not hint(h) and (z>0 or h['title'] or abs(z)<4))


def features(z,w,h,k,scan):
    if not isfinite(z) or not isfinite(w):
        raise ValueError('invalid logit')
    return [1.,max(-3.,min(z/3,3.)),max(-3.,min(w/3,3.)),float(hint(h)),
            float(k['heading']),float(h['number'] or h['strict_number']),
            float(h['close']),float(h['back'] or h['same']),float(h['section']),
            float(h['repeat']),float(scan),float(h['plan'] and h['preview'])]


def propose(z,w,h,k,scan,coeff):
    p=prob(sum(v*c for v,c in zip(features(z,w,h,k,scan),coeff,strict=True)))
    if not all(map(isfinite,coeff)):
        raise ValueError('invalid policy')
    split=int(p>=.5)
    reason='calibrated'
    if h['back'] or h['same']:
        split,reason=0,'continuation'
    elif h['number'] or h['strict_number'] or h['front']:
        split,reason=1,'number'
    elif hint(h)>0 and (h['close'] or h['legal']):
        split,reason=1,'independent_title'
    elif hint(h)<0 and not h['heading']:
        split,reason=0,'section'
    flags=[]
    if h['empty']:
        flags.append('weak_text')
    if (z>=0)!=(w>=0):
        flags.append('model_conflict')
    if hint(h)!=hint(k):
        flags.append('ocr_conflict')
    if hint(h)*(2*split-1)<0 or split!=int(z>=0):
        flags.append('cue_conflict')
    if h['heading'] and h['prev_title'] and not h['close'] and not h['number'] and not h['strict_number']:
        flags.append('consecutive_titles')
    if not hint(h) and (abs(z)<1.8 or (scan and z>0)):
        flags.append('weak_anchor')
    if scan and h['heading'] and not h['close'] and not h['number'] and not h['strict_number']:
        flags.append('uncertain_scan_title')
    if scan and not hint(h) and not hint(k) and (h['preview'] or h['title'] or h['prev_title']):
        flags.append('scan_without_anchor')
    return dict(p=p,risk=1-p if split else p,split=split,reason=reason,flags=flags)


def decide(row,policy):
    result=[]
    for z,w,h,k in zip(row['z'],row['w'],row['h'],row['k'],strict=True):
        item=propose(z,w,h,k,row['ocr']>0,policy['coeff'])
        if item['risk']>=policy['threshold']:
            item['flags'].append('risk')
        hold=bool(item['flags'])
        result.append(dict(**item,review=hold,decision=None if hold else item['split']))
    return result
