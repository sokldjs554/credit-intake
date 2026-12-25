"""CPU-independent re-scoring from saved signals and portable network weights."""
import json,sys
from pathlib import Path
from math import isfinite
from statistics import median
from collections import defaultdict
from audit71 import collect,paired,qualifies,rows,table
from audit74 import stable
from audit75 import analyze
from audit78 import check as check78,development as dev78
from stage78.plan import jobs as jobs78,R as prior
from stage79.plan import R,jobs
from stage79.policy import scores,revise,load
from stage79.budget import triage

MODEL=load()
PARAMS=MODEL['params']
SCANS=('jpeg','low','skew')


def check(r):
    ref=check78(dict(r,new=r['prior78']))
    if len(r['visual'])!=len(r['z'])+1:
        raise ValueError('invalid page count')
    for v in r['visual']:
        if (len(v['ink'])!=20 or len(v['geom'])!=9 or len(v['raw'])!=9
                or not all(map(isfinite,v['ink']+v['geom']+v['raw']+[v['angle']]))
                or v['applied']!=(.35<=abs(v['angle'])<=5)):
            raise ValueError('invalid geometry')
    if scores(r,MODEL)!=r['window'] or revise(r,PARAMS)!=r['new']:
        raise ValueError('window drift')
    for b,a in zip(r['prior78'],r['new'],strict=True):
        if (b['review'] or b['split']!=a['split']) and not a['review']:
            raise ValueError('review cleared')
        if a['decision']!=(None if a['review'] else a['split']):
            raise ValueError('review bypass')
    return dict(ref,guard=r['prior78'],new=r['new'])


def development(tag):
    if tag in ('76','77'):
        data,expected=dev78(tag)
    elif tag=='78':
        data=[r for r in rows(prior/'output.jsonl') if r['group']!='repeat']
        expected=[j for j in jobs78() if j[0]!='repeat']
    else:
        raise ValueError(tag)
    signals=[x for x in rows(R/'visual.jsonl') if x[0]==tag]
    for r,(_,v,i,x) in zip(data,signals,strict=True):
        if (r['group'],r['packet'])!=(v,i):
            raise ValueError('development alignment')
        r.update(visual=x,prior78=r['new'])
        r['window']=scores(r,MODEL)
        r['new']=revise(r,PARAMS)
    return data,expected


def timing(v,batch,t):
    for m in ('78','79'):
        times=[r['elapsed_ms'][m] for r in batch]
        if not all(isfinite(x) and x>0 for x in times):
            raise ValueError('missing elapsed time')
        t['timing'].append(dict(group=v,method=m,packets=len(batch),total_ms=round(sum(times),3),
            p50_ms=round(median(times),3),base_model_p50_ms=round(median(r['model_ms'] for r in batch),3),
            extra_ms=round(sum(r['window_ms'] for r in batch),3) if m=='79' else 0))


def ablate(r,name):
    if name in ('single','raw'):
        return revise(r,PARAMS,view=name)
    if name=='alerts_rank':
        return revise(r,PARAMS,split=False)
    if name=='rank_only':
        return revise(r,PARAMS,split=False,alerts=False)
    raise ValueError(name)


def title_metrics(v,g,stats,t):
    for key in ('title','restored','single_raw','single','window_raw','context'):
        edges=stats[2]
        t['titles'].append(dict(group=v,head=key,n=len(edges),
            rotated=sum(e['rotated'] for e in edges),
            correct=sum(int(e[key]>=.5)==e['y'] for e in edges),
            missed=sum(e[key]<.5 and e['y']==1 for e in edges),
            excess=sum(e[key]>=.5 and e['y']==0 for e in edges)))


def evaluate(data,expected,t,prefix=''):
    groups=collect(data,expected,check)
    for name in ('raw','single','rank_only','alerts_rank'):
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
                outputs=ablate(r,name) if name=='rank_only' else r['prior78' if name=='baseline' else name]
                for j,(edge,z) in enumerate(zip(outputs,r['z'],strict=True),2):
                    if edge['review']:
                        pool.append((-edge['priority'],abs(z),r['packet'],j))
            ranks[name]={(i,j):rank for rank,(_,_,i,j) in enumerate(sorted(pool),1)}
        for e in stats[2]:
            r=batch[e['packet']-1]
            j=e['right']-1
            e.update(before_priority=r['prior78'][j-1]['priority'],**r['heads'][j-1],**{('window_raw' if k=='raw' else k):a for k,a in r['window'][j-1].items()},rotated=int(r['visual'][j]['applied']),angle=r['visual'][j]['angle'])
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
    for tag in ('76','77','78'):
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
    old_out=[e for e in t['dev78_boundaries'] if e['guard']!=e['y'] and not e['guard_p20']]
    devok=devok and len(old_out)==4 and all(e['new_flag'] and (e['new']==e['y'] or e['new_p20']) for e in old_out)
    t['regression']=old_out
    ok=all(all(g[k] for k in ('docs','applications','silent_free','no_more_lost','no_more_pending')) for g in t['gates'])
    p20={(a['group'],a['method']):a['unmarked'] for a in t['budgets'] if a['budget']=='p20'}
    gains=[p20[v,'guard']-p20[v,'rank_only'] for v in ('original','reordered',*SCANS)]
    rank_ok=min(gains)>=0 and max(gains)>0
    times={m:round(sum(a['total_ms'] for a in t['timing'] if a['group'] in SCANS and a['method']==m),3) for m in ('78','79')}
    speed=times['79']<=1.15*times['78']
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
