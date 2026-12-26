"""Preserve incumbents and change a suggestion only with corroborating image evidence."""
import re
from stage81.queue import protected
from stage81.policy import clean

def folio(text):
    m=re.fullmatch(r'([1-9]\d?)\s*/\s*([1-9]\d?)',text.strip())
    if m and int(m[1])<=int(m[2]):return int(m[1]),int(m[2])

def adjacent(a,b):
    x,y=folio(a),folio(b)
    return bool(x and y and x[1]==y[1] and x[0]+1==y[0])

def routes(r):
    result={}
    for i,(a,p,s) in enumerate(zip(r['final'],r['p84'],r['signs'][1:],strict=True),2):
        if not a['review'] or s['serial'] or s['form'] or s['reverse']:continue
        if a['split'] and a['reason'] in ('independent_title','window_start'):
            result[str(i)]='folio'
        elif r['ocr'] and not a['split'] and p>=.8 and a['reason']=='keep' and not s['section']:
            result[str(i)]='attachment'
    return result

def appendix(raw):
    s=clean(raw[:95])
    return bool(re.search('대상업종.{0,7}코드번호',s) and not re.search('계속|뒷면|작성요령',s))

def decide(r,obs):
    plan=routes(r)
    if set(plan)!=set(obs) or any(type(v)!=bool for v in obs.values()):raise ValueError('invalid checks')
    out=[]
    for i,(old,candidate) in enumerate(zip(r['new'],r['final'],strict=True),2):
        # Do not inherit the failed replacement of the review queue.
        b=dict(old,flags=old['flags'].copy())
        if candidate['split']!=old['split'] and (old['review'] or candidate['reason']=='form_restart'):
            b.update(split=candidate['split'],reason=candidate['reason'],review=True,decision=None)
            b['flags'].append(candidate['reason'])
        if obs.get(str(i)) and old['review']:
            why=plan[str(i)]
            b.update(split=int(why=='attachment'),reason=why,review=True,decision=None)
            b['flags'].append(why)
        out.append(b)
    return out

def queue(batch):
    base=protected(batch)
    def key(e):return e['packet'],e['right']
    prev=base['review_now']+base['waiting']
    new=protected(batch,key='safe')
    items={key(e):e for e in new['review_now']+new['waiting']}
    if not all(key(e) in items for e in prev):raise ValueError('unmarked release')
    ordered=[items.pop(key(e)) for e in prev]+list(items.values())
    cap=base['capacity']
    for i,e in enumerate(ordered,1):
        e.update(rank=i,status='review_now' if i<=cap else 'waiting',protected=i<=len(base['review_now']))
    return dict(new,review_now=ordered[:cap],waiting=ordered[cap:])
