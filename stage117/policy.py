"""Check periodic structure across a packet and protect explicit continuation."""
from stage116.policy import combine as proposal


def recurring(scores):
    """Infer a common length only with a clean separation and no partial blocks."""
    n=len(scores)+1
    candidates=[]
    for size in range(2,7):
        if n%size or n//size<3:
            continue
        starts=set(range(size+1,n+1,size))
        covers=[p for j,p in enumerate(scores,2) if j in starts]
        body=[p for j,p in enumerate(scores,2) if j not in starts]
        if min(covers)>=.4 and max(body)<=.2 and min(covers)-max(body)>=.25 and max(covers)>=.75:
            candidates.append(starts)
    return candidates[0] if len(candidates)==1 else set()


def combine(items,scores,rows):
    out=proposal(items,scores)
    for r in rows:
        i=r['packet']
        size=len(r['safe'])
        starts=recurring([scores[i,j]['v'] for j in range(2,size+2)])
        for j in range(2,size+2):
            x=out[i,j]
            h=r['h'][j-2]
            strong=(h['continued'] or h['preview']) and r['safe'][j-2]['start']<.1
            if x['reason']=='visual_restart' and strong:
                x.update(split=x['old'],reason='continuation_guard',flag=True,release=False)
            if j in starts and not x['split']:
                if strong or h['back'] or x['old']!=x['learned']:
                    x.update(reason='period_conflict',flag=True,release=False)
                else:
                    x.update(split=1,reason='recurrent_start',flag=True,release=False)
    queue=sorted((x for x in out.values() if x['flag']),
                 key=lambda x:(x['old']==x['split'],not x['conflict'],not x['protected'],-x['risk'],x['packet'],x['right']))
    for rank,x in enumerate(queue,1):
        x.update(rank=rank,overflow=rank>len(items)//5)
    return out
