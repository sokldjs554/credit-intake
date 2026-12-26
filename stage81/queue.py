"""Protect the existing first K identities and order before prioritizing the rest."""
from stage79.queue import schedule

def protected(batch,key='new'):
    if not batch or len({x['group'] for x in batch})!=1:
        raise ValueError('one condition required')
    n=sum(len(r['z']) for r in batch)
    capacity=n//5
    def queue(k):
        return schedule([dict(r,new=r[k]) for r in batch],capacity)
    base=queue('prior81')
    trial=queue(key)
    def ident(e):
        return e['packet'],e['right']
    available={ident(e):e for e in trial}
    if any(ident(e) not in available for e in base):
        raise ValueError('review dropped')
    pinned=[ident(e) for e in base[:capacity]]
    order=pinned+[ident(e) for e in trial if ident(e) not in set(pinned)]
    result=[dict(available[k],rank=i,protected=i<=len(pinned),
                 status='review_now' if i<=capacity else 'waiting') for i,k in enumerate(order,1)]
    return dict(capacity=capacity,review_now=result[:capacity],waiting=result[capacity:],
                blocked_packets=sorted({e['packet'] for e in trial}),automatic_registration=False)
