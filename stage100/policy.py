"""Review scheduler. Keep the safety queue separate from the daily shortlist."""
from stage86c.policy import queue
from stage95.policy import rank as legacy_rank


def signals(row, i):
    b=row['safe'][i]
    h=row['h'][i]
    previous=row['h'][i-1] if i else {}
    tags=set(b['flags'])
    # A signature alone does not close an appendix. A strong classifier may
    # still split two declarations covered by one form number.
    bundled=(b['split'] and not h['number'] and h['legal'] and
             (previous.get('strict_number') or previous.get('legal')) and
             ('consent_scope' in tags or 'after_signature' in tags))
    lost_heading=(row['ocr'] and b['split'] and not h['number'] and h['heading']
                  and previous.get('strict_number') and previous.get('legal')
                  and {'override','weak_anchor','primary_conflict'}<=tags)
    repeated=(not b['split'] and h['repeat'] and previous.get('number')
              and {'context_start','two_heads_disagree'}<=tags)
    unstable=(b['split'] and not h['strict_number'] and
              'unnumbered_split' in tags and 'weak_anchor' in tags)
    return 'scope' if bundled or lost_heading else 'repeat' if repeated else 'weak' if unstable else 'none'


def key(x):
    return x['packet'],x['right']


def route(batch, model, prior):
    from .ranker import risks
    if len({r['packet'] for r in batch})!=len(batch):
        raise ValueError('duplicate packet')
    q=queue(batch)
    k=q['capacity']
    prev={key(x):x for x in legacy_rank(batch,prior)}
    rows=[]
    for r in batch:
        for i,risk in enumerate(risks(r,model)):
            x=prev[r['packet'],i+2]
            b=r['safe'][i]
            if b['split']!=x['baseline'] or bool(b['review'])!=x['flag']:
                raise ValueError("proposal mismatch")
            # Do not use rejected proposal replacements from 95.
            source=signals(r,i)
            old=x['original']
            bonus={'scope':1.,'repeat':.38,'weak':.12,'none':0.}[source]
            anchor=max(0,1-(old-1)/max(1,2*k)) if old else 0.
            score=.76*anchor+.24*risk+bonus
            rows.append(dict(packet=r['packet'],right=i+2,split=b['split'],flag=x['flag'],
                             original=old,prior95=x['rank'],prior_score=x['score'],
                             risk=risk,signal=source,priority=score,
                             automatic_registration=False))
    if k!=len(rows)//5:
        raise ValueError('budget')
    # No risk cutoff in the second pass. Group repeated adjacent warnings
    # behind the highest risk outlier of each packet.
    eligible=[x for x in rows if x['flag'] or x['signal']!='none']
    ordered=sorted(eligible,key=lambda x:(-x['priority'],key(x)))
    learned=sorted(eligible,key=lambda x:(-x['risk'],key(x)))
    by_model={key(x):i for i,x in enumerate(learned,1)}
    pos={key(x):i for i,x in enumerate(ordered,1)}
    for x in rows:
        x['blocked']=key(x) in pos
        x['learned']=by_model.get(key(x))
        x['rank']=pos.get(key(x))
        x['shortlist']=x['blocked'] and x['rank']<=k
        x['status']='now' if x['shortlist'] else 'waiting' if x['blocked'] else 'unmarked'
    return rows


def select(rows,limit):
    if type(limit)!=int or limit<0:
        raise ValueError('invalid budget')
    # Additional review must address something outside the old queue.
    capacity=len(rows)//5
    pending=[r for r in rows if r['blocked'] and
             (r['original'] is None or r['original']>capacity)]
    pool=sorted(pending,key=lambda x:(x['signal']=='none',-x['priority'],key(x)))
    seen=set()
    picks=[]
    for x in pool:
        if x['packet'] not in seen:
            seen.add(x['packet'])
            picks.append(key(x))
    return (picks+[key(x) for x in pool if key(x) not in picks])[:limit]


def apply_votes(rows, votes):
    expected=set(select(rows,2))
    if set(votes)!=expected:
        raise ValueError("VLM alignment")
    def priority(x):
        answer=votes.get(key(x),'UNKNOWN')
        if answer not in ('UNKNOWN','START','CONTINUE'):
            raise ValueError('invalid vote')
        different=answer!='UNKNOWN' and int(answer=='START')!=x['split']
        return x['priority']+(.35 if different else 0)
    result=sorted((x for x in rows if x['blocked']),key=lambda x:(-priority(x),key(x)))
    return [key(x) for x in result[:len(rows)//5]]
