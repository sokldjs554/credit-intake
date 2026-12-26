"""Recount stored predictions without model weights or source PDFs."""
import csv, json, math, statistics, random
from collections import defaultdict
from pathlib import Path
from itertools import groupby
from stage86.audit import spans, table
from .plan import jobs,R,VARIANTS,spec

def materialize(group,planned):
    v=group['group']
    raw=group['rows']
    lookup={(x['packet'],x['right']):x for x in raw}
    cap=len(raw)//5
    if len(raw)!=len(lookup) or len(planned)!=len(group['times']):
        raise ValueError('duplicated key or incomplete packet')
    if sorted(x['rank'] for x in raw)!=list(range(1,len(raw)+1)):raise ValueError('rank')
    if sorted(x['original'] for x in raw if x['flag'])!=list(range(1,1+sum(x['flag']for x in raw))):raise ValueError('base rank')
    rows=[];docs=[]
    for (cond,i,s,g),tm in zip(planned,group['times'],strict=True):
        if cond!=v or i!=tm['packet'] or not tm['aligned']:raise ValueError('input alignment')
        truth=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
        block=[]
        for j,t in enumerate(truth,2):
            a=lookup.pop((i,j))
            if (a['shortlist']!=(a['rank']<=cap) or (a['shortlist'] and not a['blocked'])
                or a['automatic_registration'] or a['flag']!=(a['original'] is not None)
                or not all(math.isfinite(a[k]) for k in ('risk','p84','score'))):raise ValueError('policy')
            err=a['split']!=t
            was=a['baseline']!=t
            old_now=bool(a['original'] and a['original']<=cap)
            block.append(dict(group=v,issuer=s['issuers'][i-1],truth=t,**a,was=int(was),err=int(err),
                              old_silent=int(was and not a['flag']),silent=int(err and not a['blocked']),
                              old_out=int(was and not old_now),outside=int(err and not a['shortlist']),
                              lost=int(err and not was),fixed=int(was and not err)))
        rows.extend(block)
        old=spans([x['baseline'] for x in block])
        new=spans([x['split'] for x in block])
        for k,span in zip(g,spans(truth),strict=True):
            docs.append(dict(group=v,key=k,pages=s['docs'][k]['pages'],issuer=s['issuers'][i-1],
                             before=int(span in old),after=int(span in new)))
    if lookup:raise ValueError('extra key')
    return rows,docs

def summary(rows,docs):
    return dict(n=len(rows),**{k:sum(int(e[k])for e in rows) for k in
                 ('was','err','fixed','lost','flag','blocked','shortlist','old_out','outside','old_silent','silent')},
                 docs=len(docs),multi=sum(d['pages']>1 for d in docs),
                 **{k:sum(d[k] for d in docs) for k in ('before','after')},
                 **{'multi_'+k:sum(d[k] for d in docs if d['pages']>1) for k in ('before','after')})

def intervals(rows):
    buckets=defaultdict(list)
    for r in rows:buckets[r['packet']].append(r)
    groups=[(len(g),sum(x['was']-x['err']for x in g),sum(x['old_out']-x['outside'] for x in g)) for g in buckets.values()]
    rng=random.Random(95);vals=[[],[]]
    for _ in range(5000):
        n,a,b=map(sum,zip(*rng.choices(groups,k=len(groups))))
        for l,x in zip(vals,[a,b]):l.append(100*x/n)
    return {k:[round(sorted(l)[i],4) for i in (124,4874)] for k,l in zip(['error_decrease_pp','outside_decrease_pp'],vals)}

def latency(times):
    x={}
    for key in ('base','fast'):
        a=sorted(t[key]['ms'] for t in times)
        x[key]=dict(n=len(a),p50=round(statistics.median(a),3),p95=a[math.ceil(.95*len(a))-1],total_s=round(sum(a)/1000,3))
    return x

def score(path):
    rows=[];docs=[];times=[];sums={}
    groups=list(map(json.loads,Path(path).read_text().splitlines()))
    for batch,(v,plan) in zip(groups,groupby(jobs(),lambda x:x[0]),strict=True):
        r,d=materialize(batch,list(plan))
        rows+=r;docs+=d;times+=batch['times']
        sums[v]=summary(r,d)
    bc=list(map(json.loads,(R.parent/'92/bench.jsonl').read_text().splitlines()))
    if len(bc)!=30 or not all(b[k]['aligned'] for b in bc for k in ('cold','pooled')):raise ValueError('replay')
    report=dict(all=summary(rows,docs),by_group=sums,uncertainty=intervals(rows),
                latency=latency(times),rank_ms=[b['ranking_ms']for b in groups],
                replay=latency([dict(base=b['cold'],fast=b['pooled'])for b in bc]),
                by_issuer={s:summary([x for x in rows if x['issuer']==s],[x for x in docs if x['issuer']==s])for s in spec()['issuers']})
    return report,rows,docs

def votes(rows,path):
    from .vlm import rerank
    x=[r for r in rows if r['group']=='original']
    y=list(map(json.loads,path.read_text().splitlines()))
    v={a['packet']:a for a in y}
    if len(y)!=len(v):raise ValueError('duplicate')
    alt=rerank(x,v)
    gold={(r['packet'],r['right']):r['truth'] for r in x}
    wrong=sum(a['answer']!='UNKNOWN' and (a['answer']=='START')!=gold[a['packet'],a['right']] for a in y)
    hold=sum(a['answer']=='UNKNOWN' for a in y)
    return dict(calls=len(y),correct=len(y)-wrong-hold,wrong=wrong,unknown=hold,
                ms=statistics.median(a['ms'] for a in y),outside_before=sum(a['outside']for a in x),
                outside_after=sum(a['err']for a in alt[len(x)//5:]))
if __name__=='__main__':
    report,rows,docs=score(R/'paired.jsonl')
    more=R.parent/'93/vlm.jsonl'
    if more.exists():report['vlm']=votes(rows,more)
    for name,a in [('boundaries',rows),('documents',docs)]:
        (R/(name+'.csv')).write_text(table(a),encoding='utf-8-sig')
    (R/'result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    for k,v in report.items():
        if k not in ('by_group','by_issuer'):print(k,v)
