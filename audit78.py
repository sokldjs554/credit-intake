"""CPU-independent re-scoring from saved signals and portable network weights."""
import json,sys
from pathlib import Path
from math import isfinite
from statistics import median
from collections import defaultdict
from audit71 import collect,paired,qualifies,rows,table
from audit74 import stable
from audit75 import analyze
from audit77 import check as check77,development as dev76
from stage77.plan import jobs as jobs77,R as prior
from stage78.plan import R,jobs
from stage78.policy import probabilities,revise,load
from stage78.budget import triage

MODEL=load()
PARAMS=MODEL['params']
SCANS=('jpeg','low','skew')


def check(r):
    ref=check77(dict(r,new=r['prior77']))
    if len(r['ink'])!=len(r['z'])+1 or any(len(x)!=20 or not all(map(isfinite,x)) for x in r['ink']):
        raise ValueError('invalid header')
    if probabilities(r,MODEL)!=r['heads'] or revise(r,PARAMS)!=r['new']:
        raise ValueError('model drift')
    for b,a in zip(r['prior77'],r['new'],strict=True):
        if (b['review'] or b['split']!=a['split']) and not a['review']:
            raise ValueError('review cleared')
        if a['decision']!=(None if a['review'] else a['split']):
            raise ValueError('review bypass')
    return dict(ref,guard=r['prior77'],new=r['new'])


def development(tag):
    if tag=='76':
        data,expected=dev76()
    elif tag=='77':
        data=[r for r in rows(prior/'output.jsonl') if r['group']!='repeat']
        expected=[j for j in jobs77() if j[0]!='repeat']
    else:
        raise ValueError(tag)
    signals=[x for x in rows(R/'ink.jsonl') if x[0]==tag]
    for r,(_,v,i,ink) in zip(data,signals,strict=True):
        if (r['group'],r['packet'])!=(v,i):
            raise ValueError('misaligned development data')
        r.update(ink=ink,prior77=r['new'])
        r['heads']=probabilities(r,MODEL)
        r['new']=revise(r,PARAMS)
    return data,expected


def timing(v,batch,t):
    for m in ('77','78'):
        times=[r['elapsed_ms'][m] for r in batch]
        if not all(isfinite(x) and x>0 for x in times):
            raise ValueError('missing elapsed time')
        t['timing'].append(dict(group=v,method=m,packets=len(batch),total_ms=round(sum(times),3),
            p50_ms=round(median(times),3),base_model_p50_ms=round(median(r['model_ms'] for r in batch),3),
            extra_ms=round(sum(r['heads_ms'] for r in batch),3) if m=='78' else 0))


def ablate(r,name):
    if name=='split_only':
        return revise(r,PARAMS,rank=False)
    if name=='alerts_rank':
        return revise(r,PARAMS,split=False)
    if name in ('risk_only','title_only','rank_only'):
        d=PARAMS.copy()
        if name=='risk_only':
            d['dispute']=0
        if name=='title_only':
            d['weight']=0
        return revise(r,d,split=False,alerts=False)
    raise ValueError(name)


def title_metrics(v,g,stats,t):
    labels=[]
    for _,seq,docs in g:
        for d in docs:
            for page in range(d['first'],d['last']+1):
                labels.append(d['source'].startswith('T') or (d['source'],page) in {
                    ('P017',6),('P016',5),('P016',6),('U018',8)})
        del labels[-len(seq)-1]
    for a,unnumbered in zip(stats[2],labels,strict=True):
        a['unnumbered']=int(unnumbered)
    for kind in (0,1):
        items=[e for e in stats[2] if e['unnumbered']==kind]
        counts=[sum(e['y']==y and int(e['title']>=.5)==p for e in items)
                for y,p in [(1,1),(1,0),(0,1),(0,0)]]
        t['titles'].append(dict(group=v,unnumbered=kind,n=len(items),
               tp=counts[0],fn=counts[1],fp=counts[2],tn=counts[3],
               before_errors=sum(e['guard']!=e['y'] for e in items),
               after_errors=sum(e['new']!=e['y'] for e in items)))


def evaluate(data,expected,t,prefix=''):
    groups=collect(data,expected,check)
    for name in ('risk_only','title_only','rank_only','alerts_rank','split_only'):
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
                outputs=ablate(r,name) if name=='rank_only' else r['prior77' if name=='baseline' else name]
                for j,(edge,z) in enumerate(zip(outputs,r['z'],strict=True),2):
                    if edge['review']:
                        pool.append((-edge['priority'],abs(z),r['packet'],j))
            ranks[name]={(i,j):rank for rank,(_,_,i,j) in enumerate(sorted(pool),1)}
        for e in stats[2]:
            r=batch[e['packet']-1]
            j=e['right']-1
            e.update(before_priority=r['prior77'][j-1]['priority'],**r['heads'][j-1])
            key=e['packet'],e['right']
            e.update(capacity=q['capacity'],**{m+'_rank' if m!='rank_only' else m:order.get(key)
                                            for m,order in ranks.items()})
            if e['new_flag']!=e['guard_flag'] or e['new']!=e['guard']:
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
        title_metrics(v,g,stats,t)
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
    def outcomes(v):
        return [stable(r) for r in data if r['group']==v]
    repeat=outcomes('original')==outcomes('repeat')
    t=defaultdict(list)
    for tag in ('76','77'):
        evaluate(*development(tag),t,'dev'+tag+'_')
    evaluate(data,list(jobs()),t)
    edges=[a for a in t['boundaries'] if a['group']!='repeat']
    t['changes']=[a for a in edges if a['guard']!=a['new']]
    t['outside']=[a for a in edges if a['new']!=a['y'] and not a['new_p20']]
    t['silent']=[a for a in edges if a['new']!=a['y'] and not a['new_flag']]
    t['pending']=[a for a in edges if a['new']!=a['y']]
    fixed={(a['group'],a['packet'],a['right']) for a in t['dev76_boundaries']
           if a['new']==a['y']==a['guard'] and a['new_flag']}
    devok={('jpeg',8,5),('original',6,7),('reordered',6,6),('jpeg',6,7),('low',6,7)}<=fixed
    ok=all(all(g[k] for k in ('docs','applications','silent_free','no_more_lost','no_more_pending')) for g in t['gates'])
    p20={(a['group'],a['method']):a['unmarked'] for a in t['budgets'] if a['budget']=='p20'}
    gains=[p20[v,'guard']-p20[v,'rank_only'] for v in ('original','reordered',*SCANS)]
    rank_ok=min(gains)>=0 and max(gains)>0
    times={m:round(sum(a['total_ms'] for a in t['timing'] if a['group'] in SCANS and a['method']==m),3) for m in ('77','78')}
    speed=times['78']<=1.15*times['77']
    full_gain=any(g['p20_gain']>0 for g in t['gates'])
    ok=ok and not any(e['guard']==e['y']!=e['new'] for e in edges)
    summary=dict(repeat=repeat,regression=devok,scan_ms=times,backend=data[0]['backend'],
          init_ms=round(data[0]['pool_init_ms'],3),speed=speed,quality=ok,rank_gain=gains,rank_ok=rank_ok,
          eligible=devok and ok and repeat and full_gain and speed,automatic_registration=False)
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
