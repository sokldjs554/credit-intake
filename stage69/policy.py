"""Portable logistic head and review guard, no dependency on a document identity."""
import math

def vector(z,h,k,f):
    return {'margin':max(-6.,min(6.,z)),
            **{n:float(h[n]) for n in ('back','same','section','heading','close','strict_number','legal','front','continued','number','prev_title','preview')},
            'reread_heading':float(k['heading']), **f}

def score(x,head):
    z=head['bias']
    for name,(mean,std,w) in head['coefficients'].items():
        v=x[name]
        if not math.isfinite(v):
            raise ValueError('invalid input')
        z+=w*max(-4,min(4,(v-mean)/std))
    if not math.isfinite(z):
        raise ValueError('invalid score')
    return 1/(1+math.exp(-max(-40,min(40,z))))

def proposals(r,models):
    for i,f in enumerate(r['features']):
        x=vector(r['z'][i],r['h'][i],r['k'][i],f)
        yield tuple(score(x,models[name]) for name in ('base','layout'))

def decide(r,models,*,visual=True):
    result=[]
    for i,(a,b) in enumerate(proposals(r,models)):
        e=r['candidate'][i]
        h,f=r['h'][i],r['features'][i]
        p=b if visual else a
        split=e['split']
        flags=list(e['flags'])
        reason='retain'
        back=h['same'] or h['back'] or h['continued'] or f['back']
        numbered=h['strict_number'] or h['front'] or f['label']
        if not split and not back:
            if f['repeat_index'] and f['label']:
                split,reason=1,'index_after_banner'
            elif p>=.75 and (f['start'] or f['form'] or h['heading'] or h['close']):
                split,reason=1,'supported_start'
            elif f['extra'] and not f['section'] and not h['section'] and (f['end'] or p>=.45):
                split,reason=1,'annex'
        if split and not numbered and p<.06 and (back or h['section']) and not f['end']:
            split,reason=0,'supported_continuation'
        if f['repeat_index']:
            flags.append('shared_banner')
        if not split and (f['extra'] or (f['start'] and not back)):
            flags.append('annex_check')
        if split!=e['split']:
            flags.append('changed_proposal')
        risk=1-p if split else p
        if risk>=.15:
            flags.append('head_conflict')
        # Low-margin, unsupported changes and overlooked attachment markers first.
        priority=risk+.18*int('annex_check' in flags)+.1*int('override' in flags)
        result.append(dict(split=split,reason=reason,review=bool(flags),decision=None if flags else split,
                           flags=flags,p=p,priority=priority))
    return result

def rank(e,z,method):
    if method=='prior':
        return e['review'],e['risk'],-abs(z)
    if method=='candidate':
        return e['review'],len(e['flags']),-abs(z)
    return e['review'],e['priority'],-abs(z)
