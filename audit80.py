"""Recompute frozen decisions, queue and exact intervals with the standard library."""
from collections import defaultdict
from statistics import median
from math import isfinite,ceil
from pathlib import Path
import json,sys
from audit79 import check,table,rows
from stage79b.policy import refine
from stage79b.plan import jobs as old_jobs
from stage80.plan import jobs,R
from stage80.policy import revise
from stage80.budget import triage
from stage80.gpu_check import verify

def validate(r):
    check(dict(r,new=r['first79']))
    if refine(r)!=r['prior80'] or revise(r)!=r['new']:
        raise ValueError('proposal drift')
    if not r['parity'] or r['control']!=r['prior80']:
        raise ValueError('accelerated baseline diverged')
    for a,b in zip(r['control'],r['new'],strict=True):
        if (a['review'] or a['split']!=b['split']) and not b['review']:
            raise ValueError('unmarked change')
    if any(x not in ('none','serial','first','ordered') for x in r['relation']):
        raise ValueError('unknown relation')

def evaluate(group,packets,t,prefix):
    for name,key in [('79b','control'),('speed','prior80'),('rank','ranked'),('80','new')]:
        queue=triage([dict(r,new=r[key]) for r,docs in packets])
        pending=queue['review_now']+queue['waiting']
        rank={(x['packet'],x['right']):x['rank'] for x in pending}
        if name=='80':
            t[prefix+'queue'].extend(pending)
        edges=[]
        exact=multi=allmulti=doc_count=ok_packet=0
        for r,docs in packets:
            n=r['packet']
            limits=[0]
            for d in docs:
                limits.append(limits[-1]+d['pages'])
            if limits[-1]!=len(r[key])+1:
                raise ValueError('edge count')
            bounds=[0]+[i for i,a in enumerate(r[key],1) if a['split']]+[limits[-1]]
            intervals=set(zip(bounds,bounds[1:]))
            ok_packet+=int(bounds==limits)
            for d,l,h in zip(docs,limits,limits[1:]):
                ok=int((l,h) in intervals)
                exact+=ok
                doc_count+=1
                allmulti+=h-l>1
                multi+=ok*(h-l>1)
                t[prefix+'documents'].append(dict(group=group,packet=n,issuer=d['issuer'],method=name,
                    first=l+1,last=h,title=d['title'],exact=ok))
            for j,(e,b,w,rel) in enumerate(zip(r[key],r['control'],r['window'],r['relation'],strict=True),2):
                truth=int(j-1 in limits)
                bad=int(e['split']!=truth)
                pos=rank.get((n,j),0)
                inside=int(0<pos<=queue['capacity'])
                row=dict(group=group,packet=n,issuer=docs[0]['issuer'],method=name,right=j,
                    y=truth,split=e['split'],error=bad,marked=int(e['review']),rank=pos or '',inside=inside,
                    outside=bad*(1-inside),lost=bad*int(b['split']==truth),fixed=(1-bad)*int(b['split']!=truth),
                    relation=rel,single=w['single'],context=w['context'],priority=e['priority'],
                    reason=e['reason'],flags='|'.join(e['flags']))
                edges.append(row)
                if name=='80' and row['outside']:
                    t[prefix+'outside'].append(row)
        t[prefix+'boundaries'].extend(edges)
        def total(k):
            return sum(x[k] for x in edges)
        t[prefix+'comparison'].append(dict(group=group,method=name,edges=len(edges),
            errors=total('error'),over=sum(x['error']*x['split'] for x in edges),
            missed=sum(x['error']*x['y'] for x in edges),outside=total('outside'),
            silent=sum(x['error']*(1-x['marked']) for x in edges),marked=total('marked'),
            budget=queue['capacity'],reviewed=total('inside'),fixed=total('fixed'),lost=total('lost'),
            exact=exact,docs=doc_count,multi=multi,multi_n=allmulti,packets_exact=ok_packet))

def latency(v,batch):
    data=dict(group=v,n=len(batch))
    for k in ('79b','80'):
        vals=sorted(r['elapsed_ms'][k] for r in batch)
        if any(not isfinite(x) or x<=0 for x in vals):
            raise ValueError('invalid measurement')
        data.update({k+'_p50':round(median(vals),3),k+'_p95':round(vals[ceil(.95*len(vals))-1],3),
                     k+'_total':round(sum(vals),3)})
    return dict(data,faster=sum(r['elapsed_ms']['80']<r['elapsed_ms']['79b'] for r in batch),
                saved_pct=round(100*(1-data['80_total']/data['79b_total']),2))

def score(data,dev=False):
    prefix='dev_' if dev else ''
    ref={(r['group'],r['packet']):r for r in rows(R/'regression.jsonl')} if dev else {}
    t=defaultdict(list)
    groups=defaultdict(list)
    for r,(v,i,s,g) in zip(data,old_jobs() if dev else jobs(),strict=True):
        if (r['group'],r['packet'])!=(v,i):
            raise ValueError('packet order')
        if dev:
            if v=='repeat':
                continue
            replay=ref.get((v,i))
            r=dict(r,prior80=r['new'],control=r['new'],relation=replay['relation'] if replay else ['none']*len(r['z']))
            r['new']=revise(r)
            if replay and r['new']!=replay['new']:
                raise ValueError('development reproduction failure')
        else:
            validate(r)
            expected=['79b','80']
            if (i+(v=='repeat'))%2:
                expected.reverse()
            if r['bench_order']!=expected:
                raise ValueError('incorrect paired order')
            if v=='repeat':
                prior=groups['original'][i-1][0]
                if any(prior[k]!=r[k] for k in ('control','new','relation','window','z')):
                    raise ValueError('repeat mismatch')
        r['ranked']=revise(r,merge=False)
        groups[v].append((r,[s['docs'][k] for k in g]))
    for v,packets in groups.items():
        evaluate(v,packets,t,prefix)
        if not dev:
            t['timing'].append(latency(v,[r for r,d in packets]))
    if not dev:
        t['timing'].append(latency('combined',[r for r in data if r['group']!='repeat']))
    return t

def reports(data):
    t=score(data)
    t.update(score(rows(R.parent/'79b/output.jsonl'),True))
    gpu=json.loads((R/'gpu79-result.json').read_bytes())
    counts=verify(gpu)
    for k,n in counts.items():
        for item in gpu[k]['timing']:
            t['gpu79'].append(dict(head=k,correct=n,n=355,device=gpu['gpu'],**item))
    return {k:table(v) for k,v in t.items() if v}

if __name__=='__main__':
    output=Path(sys.argv[2])
    output.mkdir(exist_ok=False)
    for k,v in reports(rows(Path(sys.argv[1]))).items():
        (output/(k+'.csv')).write_bytes(v.encode())
