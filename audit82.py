"""Score after inference. Recompute both the fixed and the experimental queue."""
from collections import defaultdict
from importlib import import_module
from math import isfinite
from pathlib import Path
import sys
from audit81 import audit,rows,table
from audit81c import check as previous
from stage82.plan import R
from stage82.policy import apply
from stage82.queue import exchange,identity

def validate(r):
    previous(dict(r,new=r['stage81c']))
    if apply(r)!=r['new'] or not isfinite(r['extra82']) or r['extra82']<0:
        raise ValueError('changed postprocessing or clock')
    for a,b in zip(r['stage81b'],r['new'],strict=True):
        if (a['review'] or a['split']!=b['split']) and (not b['review'] or b['decision'] is not None):
            raise ValueError('missing review')
        if not set(a['flags']).issubset(b['flags']):
            raise ValueError('lost alert')

def update(row,p,cap):
    row.update(rank=p or '',inside=int(0<p<=cap),outside=int(row['error'] and not 0<p<=cap),
               silent=int(row['error'] and not p))

def measure(stage,data):
    batches=defaultdict(list)
    out=defaultdict(list)
    jobs=import_module('stage'+stage+'.plan').jobs
    dev=stage in ('81b','81c')
    if dev:
        past=rows(R.parent/stage/'output.jsonl')
    for n,(r,(v,i,s,g)) in enumerate(zip(data,jobs(),strict=True)):
        if (r['group'],r['packet'])!=(v,i):
            raise ValueError('unpaired input')
        validate(r)
        if dev:
            ref=past[n]
            if ref['new']!=r['stage81b' if stage=='81b' else 'stage81c']:
                raise ValueError('baseline not reproduced')
        if v=='repeat':
            orig=batches['original'][i-1][0]
            if any(orig[k]!=r[k] for k in ('new','evidence82','stage81b','stage81c','z','window')):
                raise ValueError('unstable original')
        batches[v].append((r,[s['docs'][k] for k in g]))
    for v,items in batches.items():
        t=defaultdict(list)
        audit(v,items,t,[('stage81b','81b'),('stage81c','81c'),('new','82')])
        batch=[r for r,_ in items]
        trial=exchange(batch)
        cap=trial['capacity']
        q=trial['review_now']+trial['waiting']
        if {identity(e) for e in q}!={identity(e) for e in t['queue']} or len(q)!=len(t['queue']):
            raise ValueError('different review population')
        rank={identity(e):e['rank'] for e in q}
        out['trial_queue'].extend(q)
        base={identity(e):e for e in t['boundaries'] if e['method']=='81b'}
        for e in t['boundaries']:
            a=base[identity(e)]
            e.update(fixed=int(a['error'] and not e['error']),lost=int(e['error'] and not a['error']))
            if a['inside'] and a['rank']!=e['rank']:
                raise ValueError('priority dropped in fixed policy')
        fixed=[e for e in t['boundaries'] if e['method']=='82']
        for e in fixed:
            p=rank.get(identity(e),0)
            alt=dict(e,method='82_trial')
            update(alt,p,cap)
            t['boundaries'].append(alt)
            if p!=(e['rank'] or 0):
                out['moves'].append(dict(group=v,packet=e['packet'],right=e['right'],old=e['rank'],new=p,
                                          issuer=e['issuer'],error=e['error']))
            if e['error'] or e['fixed'] or e['marked']!=base[identity(e)]['marked']:
                out['cases'].append(dict(e,trial_rank=alt['rank']))
        out['documents'].extend(t['documents'])
        out['queue'].extend(t['queue'])
        out['boundaries'].extend(t['boundaries'])
        out['timing'].append(dict(t['timing'][0],policy82_ms=sum(r['extra82'] for r in batch)))
        for name in ('81b','81c','82','82_trial'):
            target='82' if name=='82_trial' else name
            m=next(dict(z) for z in t['comparison'] if z['method']==target)
            edges=[e for e in t['boundaries'] if e['method']==name]
            m.update(method=name,**{k:sum(e[k] for e in edges) for k in
                                 ('inside','silent','outside','error','fixed','lost')})
            m.update(over=sum(e['error']*e['split'] for e in edges),
                     missed=sum(e['error']*(1-e['split']) for e in edges),
                     pushed=int(name=='82_trial')*sum(e['error']*int(not e['inside'] and x['inside']) for e,x in zip(edges,fixed,strict=True)),
                     caught=int(name=='82_trial')*sum(e['error']*int(e['inside'] and not x['inside']) for e,x in zip(edges,fixed,strict=True)))
            if m['inside']>cap or m['outside']<m['silent']:
                raise ValueError('incorrect budget')
            out['comparison'].append(m)
    for method in ('81b','81c','82','82_trial'):
        selected=[x for x in out['comparison'] if x['group']!='repeat' and x['method']==method]
        out['total'].append(dict(method=method,**{k:sum(z[k] for z in selected) for k in selected[0] if k not in ('group','method')}))
        edges=[e for e in out['boundaries'] if e['method']==method and e['group']!='repeat']
        for issuer in sorted({e['issuer'] for e in edges}):
            subset=[e for e in edges if e['issuer']==issuer]
            out['issuers'].append(dict(method=method,issuer=issuer,n=len(subset),**{k:sum(e[k] for e in subset)
                                    for k in ('error','outside','silent','fixed','lost')}))
        if stage=='82':
            alt=[1-e['error'] if e['packet']==7 and e['y']==0 else e['error'] for e in edges]
            out['sensitivity'].append(dict(method=method,attached=sum(e['error'] for e in edges),separate=sum(alt)))
    a,_,b,c=out['total']
    out['gate'].append(dict(split_candidate=(not b['lost'] and b['error']<=a['error'] and b['outside']<=a['outside']
                         and b['error']+b['outside']<a['error']+a['outside']),
                         exchange_candidate=(not c['pushed'] and c['outside']<b['outside']),automatic_registration=False))
    return {k:table(v) for k,v in out.items() if v}

def save(stage,path,dest):
    files=measure(stage,rows(path))
    dest.mkdir(exist_ok=False)
    for k,v in files.items():
        (dest/(k+'.csv')).write_bytes(v.encode())
    print(files['total'],files['gate'])

if __name__=='__main__':
    save(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
