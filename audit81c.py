"""Audit the additional warnings without crediting a hold as a correction."""
from pathlib import Path
from collections import defaultdict
import sys
from audit81 import rows,table,audit
from audit81b import validate as previous
from stage81b.plan import R as old
from stage81c.plan import R,jobs
from stage81c.policy import warn

def check(r):
    previous(dict(r,new=r['stage81b']))
    if warn(r)!=r['new']:
        raise ValueError('changed warning')
    for a,b in zip(r['stage81b'],r['new'],strict=True):
        if a['split']!=b['split'] or (a['review'] and not b['review']):
            raise ValueError('unsafe change')

def reports(data,dev):
    t=defaultdict(list)
    batches=defaultdict(list)
    reference={(r['group'],r['packet']):r['new'] for r in rows(old/'output.jsonl')}
    for r in dev:
        check(r)
        v=r['group']
        if r['stage81b']!=reference[v,2]:
            raise ValueError('previous proposal mismatch')
        i=1 if v=='reordered' else 2
        a,b=r['stage81b'][i],r['new'][i]
        t['regression'].append(dict(group=v,right=i+2,y=1,split=b['split'],
                  marked_before=int(a['review']),marked_after=int(b['review']),flags='|'.join(b['flags'])))
    for r,(v,i,s,g) in zip(data,jobs(),strict=True):
        if (v,i)!=(r['group'],r['packet']):
            raise ValueError('order mismatch')
        check(r)
        if v=='repeat':
            orig=batches['original'][i-1][0]
            if any(r[k]!=orig[k] for k in ('body','new','stage81b','prior81','z')):
                raise ValueError('repeat mismatch')
        batches[v].append((r,[s['docs'][k] for k in g]))
    methods=[('prior81','80'),('stage81b','81b'),('new','81c')]
    for v,items in batches.items():
        audit(v,items,t,methods)
    for _,name in methods:
        all_rows=[r for r in t['comparison'] if r['group']!='repeat' and r['method']==name]
        t['total'].append(dict(method=name,**{k:sum(r[k] for r in all_rows) for k in all_rows[0] if k not in ('group','method')}))
        domestic=[e for e in t['boundaries'] if e['method']==name and e['group']!='repeat' and e['packet']!=1]
        t['domestic'].append(dict(method=name,edges=len(domestic),
                    **{k:sum(e[k] for e in domestic) for k in ('error','silent','marked')}))
    return {k:table(v) for k,v in t.items() if v}

if __name__=='__main__':
    dest=Path(sys.argv[2])
    dest.mkdir(exist_ok=False)
    for k,v in reports(rows(Path(sys.argv[1])),rows(Path(sys.argv[3]) if len(sys.argv)>3 else R/'dev.jsonl')).items():
        (dest/(k+'.csv')).write_bytes(v.encode())
