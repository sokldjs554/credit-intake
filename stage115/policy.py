"""No issuer, position, ground truth or condition can enter the decision."""
from math import isfinite


def decide(x,b,h,page,w,p):
    old=x['split']
    avg,low,high=p
    if old not in (0,1) or x['automatic_registration'] is not False:
        raise ValueError('invalid proposal')
    if not (0<=low<=avg<=high<=1 and 0<=x['risk']<=1 and 0<=b['start']<=1
            and all(isfinite(v) and 0<=v<=1 for v in w.values())):
        raise ValueError('invalid signal')
    new=old
    reason='retain'
    protected=x['rollback'] or 'previous_change' in x['reason']
    tags=set(b['flags'])
    if x['old_flag'] and not protected and not (h['back'] or h['continued'] or page['reverse'] or h['section']):
        # Learned head must be corroborated. A first-page heading or a signed
        # ending protects an existing split from a weak continuation vote.
        independent=('independent_title' in tags and 'consent_scope' not in tags
                     and not h['plan'] and not h['prev_title'])
        if not old and independent and low>.5 and w['single']>=.6 and b['start']>=.25 and x['risk']>=.5:
            new,reason=1,'net_start'
        elif old and avg<.5 and h['heading'] and not any(h[k] for k in ('title','number','signed','close')):
            new,reason=0,'net_continue'
        # Independent cross-checks are reported separately from learned corrections.
        elif not old and h['repeat'] and page['sparse'] and min(w['context'],w['single'])>=.85 and 'two_heads_disagree' in tags:
            new,reason=1,'repeated_header_conflict'
        elif old and not h['number'] and h['heading'] and w['context']<.08 and w['single']<.35 and 'sequence_conflict' in tags:
            new,reason=0,'sequence_conflict'
    confidence=low if old else 1-high
    corroborated=(w['single']>=.75 if old else w['single']<=.25)
    # Never remove mandatory, uncertain or modified proposals. A surprising change
    # is visible even if it was outside the old batch shortlist.
    change=new!=old
    release=bool(x['flag'] and not change and not x['mandatory'] and not protected
                 and not page['sparse'] and not h['empty'] and x['risk']<.20
                 and confidence>=.80 and corroborated)
    alert=change or (x['flag'] and not release)
    return dict(old=old,net=int(avg>=.5),learned=new if reason.startswith('net_') else old,
                split=new,p=avg,low=low,high=high,reason=reason,before_flag=x['flag'],
                protected=x['mandatory'] or protected,release=release,flag=alert,
                risk=x['risk'],automatic_registration=False)


def apply(batch,proposals,scores):
    expected={(r['packet'],j+2):(r,j) for r in batch for j in range(len(r['safe']))}
    if (len({r['packet'] for r in batch})!=len(batch) or len(expected)!=len(proposals)
        or set(expected)!={(x['packet'],x['right']) for x in proposals}
        or set(expected)!=set(scores)):
        raise ValueError('unaligned')
    items=[]
    for x in proposals:
        k=x['packet'],x['right']
        r,i=expected[k]
        z=decide(x,r['safe'][i],r['h'][i],r['signs'][i+1],r['window'][i],scores[k])
        items.append(dict(packet=k[0],right=k[1],**z))
    alerts=[x for x in items if x['flag']]
    alerts.sort(key=lambda x:(x['old']==x['split'],not x['protected'],-x['risk'],x['packet'],x['right']))
    for i,x in enumerate(alerts,1):
        x['rank']=i
    for x in items:
        x.setdefault('rank',0)
        x['overflow']=x['rank']>len(items)//5
    return items
