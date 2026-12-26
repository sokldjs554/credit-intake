"""Pair the extra OCR with 82 on identical packets, accounting for unchanged flags."""
from collections import defaultdict
import math,sys
from pathlib import Path
from audit81 import audit,rows,table
from audit82 import validate
from stage82.plan import R as old,jobs as old_jobs
from stage82b.plan import R,jobs
from stage82b.policy import revise,routes

def restore(data):
    for src,crop in zip(rows(old/'output.jsonl'),data,strict=True):
        if (src['group'],src['packet'])!=(crop['group'],crop['packet']):
            raise ValueError('wrong packet')
        r=dict(src,stage82=src['new'],reread=crop['reread'],extra82b=crop['extra82b'])
        r['new']=revise(r)
        yield r

def reports(data,dev):
    t=defaultdict(list)
    groups=defaultdict(list)
    origins=old_jobs() if dev else jobs()
    for r,(v,i,s,g) in zip(restore(data) if dev else data,origins,strict=True):
        if (v,i)!=(r['group'],r['packet']):
            raise ValueError('wrong group')
        validate(dict(r,new=r['stage82']))
        if (revise(r)!=r['new'] or not math.isfinite(r['extra82b']) or r['extra82b']<0):
            raise ValueError('invalid result')
        if v=='repeat':
            ref=groups['original'][i-1][0]
            if any(ref[k]!=r[k] for k in ('new','stage82','z','reread','evidence82')):
                raise ValueError('repeat drift')
        for left,right in zip(r['stage82'],r['new'],strict=True):
            if left['review']!=right['review'] or left['priority']!=right['priority']:
                raise ValueError('review burden changed')
            if left['split']!=right['split'] and (not right['review'] or right['decision'] is not None):
                raise ValueError('unreviewed intervention')
        groups[v].append((r,[s['docs'][k] for k in g]))
    methods=[('stage81b','81b'),('stage82','82'),('new','82b')]
    for v,items in groups.items():
        x=defaultdict(list)
        audit(v,items,x,methods)
        base={(e['packet'],e['right']):e for e in x['boundaries'] if e['method']=='82'}
        for e in x['boundaries']:
            a=base[e['packet'],e['right']]
            e.update(fixed=int(a['error'] and not e['error']),lost=int(not a['error'] and e['error']))
            if e['method']=='82b':
                if e['rank']!=a['rank']:
                    raise ValueError('rank change')
                r=items[e['packet']-1][0]
                k=str(e['right'])
                if e['error'] or e['fixed'] or k in r['reread']:
                    t['cases'].append(dict(e,route=routes(r).get(k,''),cue=r['reread'].get(k,'')))
        for m in x['comparison']:
            edges=[e for e in x['boundaries'] if e['method']==m['method']]
            m.update(fixed=sum(e['fixed']for e in edges),lost=sum(e['lost'] for e in edges),
                     over=sum(e['error']*e['split'] for e in edges),missed=sum(e['error']*(1-e['split']) for e in edges))
        for name in ('boundaries','documents','comparison','queue'):
            t[name].extend(x[name])
        t['timing'].append(dict(group=v,baseline_ms=sum(sum(r['ms81'])+r['extra82'] for r,_ in items),
                                incremental_ms=sum(r['extra82b']for r,_ in items),
                                calls=sum(len(r['reread']) for r,_ in items)))
    for _,method in methods:
        ms=[x for x in t['comparison'] if x['group']!='repeat' and x['method']==method]
        t['total'].append(dict(method=method,**{k:sum(m[k] for m in ms) for k in ms[0] if k not in ('group','method')}))
    _,a,b=t['total']
    ok=(not b['lost'] and b['error']<=a['error'] and b['outside']<=a['outside'] and
        b['silent']<=a['silent'] and (b['error']<a['error'] or b['outside']<a['outside']))
    t['gate'].append(dict(eligible=ok,automatic_registration=False))
    return {k:table(v) for k,v in t.items() if v}

if __name__=='__main__':
    dest=Path(sys.argv[2])
    files=reports(rows(Path(sys.argv[1])),'--dev' in sys.argv)
    dest.mkdir(exist_ok=False)
    for k,v in files.items():
        (dest/(k+'.csv')).write_bytes(v.encode())
    print(files['total'],files['gate'])
