"""Independent, offline scoring for the frozen 75 comparison."""
from collections import Counter,defaultdict
import json,sys
from pathlib import Path
from statistics import median
from math import isfinite
from audit71 import collect,paired,qualifies,rows,table,analyze as previous_stats
from audit72b import checks as verify
from audit74 import stable
from stage73.policy import propose
from stage74.policy import adjust,routes
from stage74.plan import R as old,jobs as prior_jobs
from stage75.policy import apply,score,serial
from stage75.risk import load
from stage75.plan import R,jobs
from stage75.budget import triage

MODEL=load()

def check(r):
    base=verify(dict(r,new=r['selected']))
    if routes(r)!=r['routes'] or propose(r,r['selected'])!=r['legacy'] or adjust(r)!=r['old']:
        raise ValueError('74 mismatch')
    if score(r,MODEL)!=r['risk'] or apply(r)!=r['new']:
        raise ValueError('75 mismatch')
    for e,a in zip(r['evidence'],r['regions'],strict=True):
        if a['calls'] not in (0,1,2) or a['calls']==2 and a['kind']!='inverse':
            raise ValueError('extra calls')
        if a['code'] and (not a['calls'] or e['number'] or e['conflict']):
            raise ValueError('unjustified label')
    for e,b,z in zip(r['new'],r['old'],r['z'],strict=True):
        if (e['split']!=b['split'] or b['review'] or e['split']!=int(z>=0)) and not e['review']:
            raise ValueError('silent override')
        if e['decision']!=(None if e['review'] else e['split']):
            raise ValueError('review bypass')
    return dict(base,guard=r['old'],new=r['new'])

def development():
    dev=rows(R/'dev.jsonl')
    refs={(r['group'],r['packet']):r for r in rows(old/'output.jsonl')}
    stream=[]
    for v,i,regions in dev:
        r=refs[v,i]
        r['old']=r.pop('new')
        r['regions']=regions
        r['risk']=score(r,MODEL)
        r['new']=apply(r)
        stream.append(r)
    return stream,[j for j in prior_jobs() if j[0]!='repeat']

def analyze(g):
    # A silent error is never in the review queue, even with unused slots.
    stats=previous_stats(g)
    edges=[e for _,seq,_ in g for e in seq]
    for m in ('new','guard'):
        for counter in stats[-1].values():
            counter[m+'_miss']=0
    order={'guard':('guard','guard'),'new':('new','new'),'plain':('plain','plain'),
           'rerank':('guard','new'),'resplit':('new','guard')}
    for b in stats[1]:
        m=b['method']
        pred,policy=order[m]
        chosen=sorted([j for j,e in enumerate(edges) if e[policy]['review']],
            key=lambda j:(-edges[j][policy]['priority'],abs(edges[j]['z'])))[:b['review']]
        selected=set(chosen)
        missed=[e for j,e in enumerate(edges) if j not in selected and e['y']!=e[pred]['split']]
        b.update(used=len(selected),unmarked=len(missed),fn=sum(e['y'] for e in missed))
        b['fp']=len(missed)-b['fn']
        if b['budget']=='p20' and m in ('guard','new'):
            for e in missed:
                stats[-1][e['issuer']][m+'_miss']+=1
            for j,e in enumerate(stats[2]):
                e[m+'_p20']=int(j in selected)
    return stats

def timing(v,batch):
    for m in ('prior','current'):
        times=[r[m+'_ms'] for r in batch]
        if not all(isfinite(t) and t>0 for t in times):
            raise ValueError('invalid time')
        current=m=='current'
        calls=sum(a['calls'] for r in batch for a in r['regions']) if current else 0
        yield dict(group=v,method=m,packets=len(batch),title_calls=sum(sum(r['calls']) for r in batch),
                   region_calls=calls,p50_ms=round(median(times),3),total_ms=round(sum(times),3),
                   model_p50=round(median((r if current else r['baseline'])['model_ms'] for r in batch),3),
                   region_p50=round(median(r['label_ms'] for r in batch),3) if current else 0,
                   rank_p50=round(median(r['rank_ms'] for r in batch),3) if current else 0)

def evaluate(data,expected,t,prefix=''):
    groups=collect(data,expected,check)
    for name in ('risk_only','label_only'):
        def other(r):
            return dict(check(r),new=apply(r,rank=name=='risk_only',labels=name=='label_only'))
        for v,g in collect(data,expected,other).items():
            c,b,*_=analyze(g)
            t[prefix+'comparison'].append(dict(c[-1],method=name))
            t[prefix+'budgets'].extend(dict(x,method=name) for x in b if x['method']=='new')
    for v,g in groups.items():
        stats=analyze(g)
        for name,items in zip(['comparison','budgets','boundaries','documents','review'],stats[:-1],strict=True):
            t[prefix+name].extend(items)
        batch=[r for r in data if r['group']==v]
        q=triage(batch)
        for status in ('review_now','waiting'):
            t[prefix+'queue'].extend(q[status])
        if {(x['packet'],x['right']) for x in q['review_now']}!={(x['packet'],x['right']) for x in stats[2] if x['new_p20']}:
            raise ValueError('ranking mismatch')
        if prefix:
            continue
        t['paired'].append(paired(v,stats[-1]))
        t['timing'].extend(timing(v,batch))
        t['gates'].append(qualifies(stats))
        for e in stats[2]:
            e['risk74']=batch[e['packet']-1]['risk'][e['right']-2]
        t['ranking'].append(dict(group=v,reviewed=len(q['review_now']),waiting=len(q['waiting']),
            brier=round(sum((e['risk74']-int(e['guard']!=e['y']))**2 for e in stats[2])/len(stats[2]),6)))

def numbers(data,expected,t):
    labels=json.loads((R/'numbers.json').read_bytes())
    counts=defaultdict(Counter)
    for r,(v,i,s,g) in zip(data,expected,strict=True):
        gold=sum((labels[k] for k in g),[])
        for j,(target,e,a) in enumerate(zip(gold,r['evidence'],r['regions'],strict=True),1):
            before=str(e['number']) if e['number'] else ''
            after=before or serial(a['code'])
            t['regions'].append(dict(group=v,packet=i,page=j,target=target,before=before,after=after,**a))
            for method,p in [('prior',before),('current',after)]:
                m=counts[v,method]
                if target:
                    m['correct' if p==target else 'wrong' if p else 'empty']+=1
                else:
                    m['false_positive' if p else 'negative']+=1
    for (v,m),c in counts.items():
        t['numbers'].append(dict(group=v,method=m,**{k:c[k] for k in
           ('correct','wrong','empty','false_positive','negative')}))

def build(path=R/'output.jsonl'):
    data=rows(path)
    if [stable(r) for r in data if r['group']=='original']!=[stable(r) for r in data if r['group']=='repeat']:
        raise ValueError('repeat mismatch')
    t=defaultdict(list)
    evaluate(*development(),t,'dev_')
    expected=list(jobs())
    evaluate(data,expected,t)
    numbers(data,expected,t)
    reg={(1,11),(2,5)}<={(a['packet'],a['right']) for a in t['dev_boundaries'] if a['group']=='skew'
                         and a['guard']!=a['y']==a['new'] and a['new_flag']}
    t['changes']=[a for a in t['boundaries'] if a['new']!=a['guard'] and a['group']!='repeat']
    t['outside']=[a for a in t['boundaries'] if a['y']!=a['new'] and not a['new_p20'] and a['group']!='repeat']
    scans=('jpeg','low','skew')
    def total(m):
        return sum(a['total_ms'] for a in t['timing'] if a['group'] in scans and a['method']==m)
    ratio=total('current')/total('prior')
    ok=all(all(g[k] for k in ('docs','silent_free','no_more_lost','no_more_pending')) for g in t['gates'])
    gain=any(g['p20_gain']>0 for g in t['gates'] if g['group'] in scans)
    summary=dict(repeat=True,regression=reg,scan_gain=gain,scan_time_ratio=round(ratio,5),
                 eligible=ok and reg and gain and ratio<=1.15,automatic_registration=False)
    files={k+'.csv':table(v).replace('lost70,fixed70','lost_baseline,fixed_baseline') for k,v in t.items() if v}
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
