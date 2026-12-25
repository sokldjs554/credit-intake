"""A disjoint queue test. Compare the very same boundary decisions at fixed capacity."""
from collections import defaultdict
from statistics import median
from pathlib import Path
from math import isfinite
import sys
from audit80 import check,refine,revise,rows,table,triage
from stage80b.plan import jobs,R
from stage80b.risk import rescore,load
from stage80b.gate import decide

def reports(data):
    m=load()
    groups=defaultdict(list)
    t=defaultdict(list)
    for r,(v,i,s,g) in zip(data,jobs(),strict=True):
        if (v,i)!=(r['group'],r['packet']):
            raise ValueError('order mismatch')
        check(dict(r,new=r['first79']))
        if refine(r)!=r['prior80'] or revise(r)!=r['new'] or rescore(r,m)!=r['reranked']:
            raise ValueError('score drift')
        if not 0<r['rank_extra_ms'] or not isfinite(r['rank_extra_ms']):
            raise ValueError('missing timing')
        if v=='repeat':
            previous=groups['original'][i-1][0]
            if previous['new']!=r['new'] or previous['reranked']!=r['reranked']:
                raise ValueError('repeat mismatch')
        limits=[0]
        for key in g:
            limits.append(limits[-1]+s['docs'][key]['pages'])
        if len(r['new'])+1!=limits[-1]:
            raise ValueError('wrong packet size')
        groups[v].append((r,limits,s['issuers'][i-1]))
    for v,batch in groups.items():
        q0=triage([r for r,_,_ in batch])
        q1=triage([dict(r,new=r['reranked']) for r,_,_ in batch])
        if q0['capacity']!=q1['capacity'] or q1['capacity']!=7:
            raise ValueError('budget changed')
        ranks=[]
        for q in (q0,q1):
            ranks.append({(x['packet'],x['right']):x['rank'] for x in q['review_now']+q['waiting']})
        t['queue'].extend(q1['review_now']+q1['waiting'])
        edges=[]
        exact=0
        for r,limits,issuer in batch:
            bounds=[0]+[i for i,a in enumerate(r['new'],1) if a['split']]+[limits[-1]]
            intervals=set(zip(bounds,bounds[1:]))
            exact+=sum(p in intervals for p in zip(limits,limits[1:]))
            for j,(a,b) in enumerate(zip(r['new'],r['reranked'],strict=True),2):
                if a['split']!=b['split'] or (a['review'] and not b['review']):
                    raise ValueError('proposal changed')
                key=r['packet'],j
                p,k=[x.get(key,0) for x in ranks]
                truth=int(j-1 in limits)
                bad=int(b['split']!=truth)
                e=dict(group=v,packet=r['packet'],issuer=issuer,right=j,y=truth,split=b['split'],error=bad,
                       before_rank=p or '',after_rank=k or '',outside_before=int(bad and not 0<p<=7),
                       outside_after=int(bad and not 0<k<=7),silent_before=bad*int(not p),
                       silent_after=bad*int(not k),score=b['risk80b'],flags='|'.join(b['flags']))
                edges.append(e)
                if bad:
                    t['errors'].append(e)
        t['boundaries'].extend(edges)
        fields=['error','outside_before','outside_after','silent_before','silent_after']
        t['comparison'].append(dict(group=v,edges=len(edges),budget=7,exact=exact,
               **{k:sum(e[k] for e in edges) for k in fields},
               marked_before=len(ranks[0]),marked_after=len(ranks[1]),
               p50_ms=median(r['rank_extra_ms'] for r,_,_ in batch)))
    t["gate"].append(decide(t["comparison"]))
    return {k:table(v) for k,v in t.items() if v}

if __name__=='__main__':
    output=Path(sys.argv[2])
    output.mkdir(exist_ok=False)
    for k,v in reports(rows(Path(sys.argv[1]))).items():
        (output/(k+'.csv')).write_bytes(v.encode())
