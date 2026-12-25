"""Rebuild the audit from frozen OCR signals and queue decisions, offline."""
import sys,json
from pathlib import Path
from collections import defaultdict
from math import isfinite
from statistics import median
from itertools import permutations
from audit71 import collect, paired, qualifies, rows, table
from audit74 import stable
from audit75 import analyze, check as check75
from stage76.plan import R as prior, jobs as prior_jobs
from stage76.policy import revise as previous
from stage77.plan import R,jobs
from stage77.policy import revise,route
from stage77.budget import triage

SCANS=('jpeg','low','skew')


def check(r):
    ref=check75(dict(r,new=r['fast_only']))
    if previous(r)!=r['baseline'] or revise(r)!=r['new']:
        raise ValueError('proposals changed')
    for reason,x in zip(route(r),r['context'],strict=True):
        extra=reason=='possible_continuation' and x['roster']
        if x['trigger']!=reason or x['calls']!=bool(reason)+extra:
            raise ValueError('unexpected OCR')
        if not reason and any(x.values()) or x['parent'] and not extra:
            raise ValueError('unjustified evidence')
    for b,a in zip(r['baseline'],r['new'],strict=True):
        if (b['review'] or b['split']!=a['split']) and not a['review']:
            raise ValueError('review cleared')
        if a['decision']!=(None if a['review'] else a['split']):
            raise ValueError('review bypass')
    return dict(ref,guard=r['baseline'],new=r['new'])


def development():
    it=iter(rows(R/'dev.jsonl'))
    inputs=[]
    expected=[]
    for r,job in zip(rows(prior/'output.jsonl'),prior_jobs(),strict=True):
        if r['group']=='repeat':
            continue
        v,i,ctx=next(it)
        if (v,i)!=job[:2] or (v,i)!=(r['group'],r['packet']):
            raise ValueError('dev order')
        expected.append(job)
        a=dict(r,baseline=r['new'],context=ctx)
        inputs.append(dict(a,new=revise(a)))
    if next(it,None) is not None:
        raise ValueError('unexpected dev input')
    return inputs,expected


def timing(v,batch,t):
    for m in ('76','77'):
        times=[r['elapsed_ms'][m] for r in batch]
        if not all(isfinite(x) and x>0 for x in times):
            raise ValueError('missing elapsed time')
        calls=sum(a['calls'] for r in batch for a in r['context']) if m=='77' else 0
        t['timing'].append(dict(group=v,method=m,packets=len(batch),
            context_calls=calls,total_ms=round(sum(times),3),p50_ms=round(median(times),3),
            model_p50_ms=round(median(r['forward_ms'][m] for r in batch),3),
            context_ms=round(sum(r['context_ms'] for r in batch),3) if m=='77' else 0))


def ablate(r,name):
    if name=='split_only':
        return revise(r,rank=False)
    alerts=revise(r,decide=False)
    if name=='alerts_rank':
        return alerts
    if name!='rank_only':
        raise ValueError(name)
    return [dict(b,priority=a['priority']) for b,a in zip(r['baseline'],alerts,strict=True)]


def evaluate(data,expected,t,prefix=''):
    groups=collect(data,expected,check)
    for name in ('rank_only','alerts_rank','split_only'):
        def variant(r):
            return dict(check(r),new=ablate(r,name))
        for g in collect(data,expected,variant).values():
            c,b,*_=analyze(g)
            t[prefix+'comparison'].append(dict(c[-1],method=name))
            t[prefix+'budgets'].extend(dict(x,method=name) for x in b if x['method']=='new')
    for v,g in groups.items():
        stats=analyze(g)
        for name,items in zip(['comparison','budgets','boundaries','documents','review'],stats[:-1],strict=True):
            t[prefix+name].extend(items)
        batch=[r for r in data if r['group']==v]
        q=triage(batch)
        for k in ('review_now','waiting'):
            t[prefix+'queue'].extend(q[k])
        chosen={(e['packet'],e['right']) for e in stats[2] if e['new_p20']}
        if chosen!={(e['packet'],e['right']) for e in q['review_now']}:
            raise ValueError('different review queue')
        # Keep original flags fixed for the pure reordering comparison.
        ranks={}
        for name in ('baseline','rank_only','new'):
            pool=[]
            for r in batch:
                outputs=ablate(r,name) if name=='rank_only' else r[name]
                for j,(edge,z) in enumerate(zip(outputs,r['z'],strict=True),2):
                    if edge['review']:
                        pool.append((-edge['priority'],abs(z),r['packet'],j))
            ranks[name]={(i,j):rank for rank,(_,_,i,j) in enumerate(sorted(pool),1)}
        for e in stats[2]:
            r=batch[e['packet']-1]
            j=e['right']-1
            e.update(before_priority=r['baseline'][j-1]['priority'],**r['context'][j])
            key=e['packet'],e['right']
            e.update(capacity=q['capacity'],**{m+'_rank' if m!='rank_only' else m:order.get(key)
                                            for m,order in ranks.items()})
            if e['trigger']:
                t[prefix+'routes'].append(e)
        # Observed ranks are retrospective diagnostics. They do not feed the policy.
        for label,field,decision in [('guard','baseline_rank','guard'),('rank_only','rank_only','guard'),
                                     ('new','new_rank','new')]:
            wrong=[a for a in stats[2] if a[decision]!=a['y']]
            missing=sum(x[field] is None for x in wrong)
            ranks_of_errors=[x[field] for x in wrong if x[field] is not None]
            capacity=q['capacity']
            outside=missing+sum(k>capacity for k in ranks_of_errors)
            report=next(b for b in t[prefix+'budgets'] if b['group']==v and b['method']==label and b['budget']=='p20')
            if outside!=report['unmarked']:
                raise ValueError('budget accounting inconsistent')
            t[prefix+'priority'].append(dict(group=v,method=label,capacity=capacity,errors=len(wrong),
                flagged=len(ranks[label if label!='guard' else 'baseline']),
                inside=len(wrong)-outside,waiting=outside-missing,unflagged=missing,outside=outside,
                last_error_rank=None if missing else max(ranks_of_errors,default=0)))
        if prefix:
            continue
        t['paired'].append(paired(v,stats[-1]))
        t['gates'].append(qualifies(stats))
        timing(v,batch,t)
        for meta,seq,docs in g:
            items=[d for d in stats[3] if d['packet']==meta['packet']]
            sel=[a for a,d in zip(items,docs,strict=True) if d['pages']>1 and d['kind']=='application']
            t['issuers'].append(dict(**meta,docs=len(items),before=sum(d['guard'] for d in items),
                after=sum(d['new'] for d in items),multi=len(sel),before_multi=sum(d['guard'] for d in sel),
                after_multi=sum(d['new'] for d in sel),outside=stats[-1][meta['issuer']]['new_miss']))


def build(path=R/'output.jsonl'):
    data=rows(path)
    orders=list(permutations(('76','77')))
    for j,r in enumerate(data):
        if tuple(r['sequence'])!=orders[j%2]:
            raise ValueError('unexpected order')
    def outcomes(v):
        return [stable({k:x for k,x in r.items() if k!='sequence'}) for r in data if r['group']==v]
    repeat=outcomes('original')==outcomes('repeat')
    t=defaultdict(list)
    dev,refs=development()
    evaluate(dev,refs,t,'dev_')
    evaluate(data,list(jobs()),t)
    edges=[a for a in t['boundaries'] if a['group']!='repeat']
    t['changes']=[a for a in edges if a['guard']!=a['new']]
    t['outside']=[a for a in edges if a['new']!=a['y'] and not a['new_p20']]
    t['silent']=[a for a in edges if a['new']!=a['y'] and not a['new_flag']]
    t['pending']=[a for a in edges if a['new']!=a['y']]
    fixed={(a['group'],a['packet'],a['right']) for a in t['dev_boundaries']
           if a['new']==a['y']!=a['guard'] and a['new_flag']}
    devok={('jpeg',8,5),('original',6,7),('reordered',6,6),('jpeg',6,7),('low',6,7)}<=fixed
    ok=all(all(g[k] for k in ('docs','applications','silent_free','no_more_lost','no_more_pending')) for g in t['gates'])
    p20={(a['group'],a['method']):a['unmarked'] for a in t['budgets'] if a['budget']=='p20'}
    gains=[p20[v,'guard']-p20[v,'rank_only'] for v in ('original','reordered',*SCANS)]
    rank_ok=min(gains)>=0 and max(gains)>0
    times={m:round(sum(a['total_ms'] for a in t['timing'] if a['group'] in SCANS and a['method']==m),3) for m in ('76','77')}
    speed=times['77']<=1.15*times['76']
    summary=dict(repeat=repeat,regression=devok,scan_ms=times,backend=data[0]['backend'],
          init_ms=round(data[0]['pool_init_ms'],3),speed=speed,quality=ok,rank_gain=gains,rank_ok=rank_ok,
          eligible=devok and ok and repeat and rank_ok and speed,automatic_registration=False)
    files={k+'.csv':table(v).replace('lost70,fixed70','lost_baseline,fixed_baseline') for k,v in t.items() if v}
    for k in ('outside','silent','changes','pending','routes'):
        files.setdefault(k+'.csv',table(edges[:1]).splitlines()[0]+'\n')
    files['summary.json']=json.dumps(summary,indent=2)+'\n'
    return files


if __name__=='__main__':
    output=build(Path(sys.argv[1]) if len(sys.argv)>1 else R/'output.jsonl')
    if len(sys.argv)>2:
        target=Path(sys.argv[2])
        target.mkdir(exist_ok=True)
        for k,v in output.items():
            with (target/k).open('x',encoding='utf8',newline='') as f:
                f.write(v)
    print(output['summary.json'])
