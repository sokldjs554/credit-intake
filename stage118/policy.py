"""Require agreement on restarts; an image alone cannot revoke an OCR decision."""
from stage117.policy import combine as previous


def combine(items,scores,rows,seq):
    if set(seq)!=set(scores):
        raise ValueError('sequence order')
    prior=previous(items,scores,rows)
    result={}
    for x in items:
        k=x['packet'],x['right']
        a=prior[k]
        q=seq[k]
        if len(q)!=3 or not all(0<=p<=1 for p in q):
            raise ValueError('invalid GRU output')
        old=x['old']
        net=int(sum(q)>=1.5)
        avg=sum(q)/3
        support=min(q) if net else 1-max(q)
        agrees=net==a['split']
        proposed=old
        reason='retain'
        if net!=old:
            if agrees and support>=.55:
                reason='confirmed'
                proposed=net
            elif support>=.85 and x['before_flag'] and not x['protected']:
                reason='sequence'
                proposed=net
        disagreement=net!=old
        # Never clear a corrected, protected or uncertain case. No high visual
        # score can itself suppress or create a review item.
        release=bool(x['before_flag'] and not (disagreement or x['protected']) and support>=.92
                     and a['split']==old and x['risk']<.20
                     and (x['release'] or (a['release'] and not a['conflict'])))
        flag=bool(disagreement or x['protected'] or (x['before_flag'] and not release))
        result[k]=dict(packet=k[0],right=k[1],old=old,net=net,learned=a['split'],split=proposed,
                       flag=flag,protected=x['protected'],release=release,before_flag=x['before_flag'],
                       reason=reason,score=round(avg,6),risk=x['risk'],support=round(support,6),
                       visual=a['v'],automatic_registration=False)
    queue=sorted((x for x in result.values() if x['flag']),
                 key=lambda x:(x['net']==x['old'],not x['protected'],-x['risk'],x['packet'],x['right']))
    for i,x in enumerate(queue,1):
        x['rank']=i
    for x in result.values():
        x.setdefault('rank',0)
        x['overflow']=x['rank']>len(items)//5
    return result
