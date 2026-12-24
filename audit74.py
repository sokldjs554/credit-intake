"""Offline re-score without access to full images or text. guard=73, new=74."""
import json,sys
from collections import defaultdict
from pathlib import Path
from statistics import median
from math import isfinite
from audit71 import analyze,collect,paired,qualifies,rows,table
from audit72b import checks as verify
from stage72.policy import decide
from stage72b.policy import refine
from stage73.policy import SKIP,propose,select
from stage73.plan import R as old, jobs as recent
from stage74.policy import adjust,routes
from stage74.plan import R,jobs
from stage74.budget import triage

def check(r):
    baseline=dict(r,**r['baseline'])
    base=verify(dict(baseline,new=baseline['selected']))
    if select(r)!=baseline['routes'] or routes(r)!=r['routes']:
        raise ValueError('routing')
    for x in [baseline,r]:
        for why,n,q in zip(x['routes'],x['calls'],x['evidence'],strict=True):
            if n not in (0,1,2) or (n==0)!=(why in SKIP) or (n==0)!=(q['mode']=='skipped'):
                raise ValueError('unexpected OCR count')
            if n<2 and q['area_number'] or not n and q['band_number']:
                raise ValueError('stale read')
    if propose(baseline,baseline['selected'])!=baseline['new']:
        raise ValueError('changed 73')
    if decide(r)!=r['a72'] or refine(r)!=r['selected'] or propose(r,r['selected'])!=r['legacy']:
        raise ValueError('selective mismatch')
    if adjust(r)!=r['new']:
        raise ValueError('boundary mismatch')
    for e,b,z in zip(r['new'],r['legacy'],r['z'],strict=True):
        if (e['split']!=b['split'] or b['review'] or e['split']!=int(z>=0)) and not e['review']:
            raise ValueError('silent override')
        if e['decision']!=(None if e['review'] else e['split']):
            raise ValueError('decision')
    return dict(base,guard=baseline['new'],new=r['new'])

def development():
    stream=[]
    original={(x['group'],x['packet']):x for x in rows(old/'output.jsonl')}
    for x in rows(R/'dev.jsonl'):
        b=original[x['group'],x['packet']]
        if any(x[k]!=b[k] for k in ('z','prev','markers','guard','order','ocr')):
            raise ValueError('development mismatch')
        stream.append(dict(x,baseline=b))
    return collect(stream,(j for j in recent() if j[0]!='repeat'),check)

def timing(v,batch):
    out=[]
    for label in ['prior','current']:
        times=[x[label+'_ms'] for x in batch]
        if not all(isfinite(t) and t>0 for t in times):
            raise ValueError('invalid time')
        prior=label=='prior'
        n=sum(len(x['calls']) for x in batch)
        vals=[x['baseline'] if prior else x for x in batch]
        redo=sum(k>0 for x in vals for k in x['calls'])
        calls=sum(sum(x['calls']) for x in vals)
        out.append(dict(group=v,method=label,packets=len(times),pages=n,redo=redo,calls=calls,
            p50_ms=round(median(times),3),max_ms=round(max(times),3),total_ms=round(sum(times),3),
            recovery_p50=round(median(x['recovery_ms'] for x in vals),3),
            primary_p50=round(median(x['model_ms'] for x in vals),3)))
    return out

def stable(r):
    return {k:(stable(v) if isinstance(v,dict) else v) for k,v in r.items()
            if not k.endswith('_ms') and k not in ('group','first')}

def build(path=R/'output.jsonl'):
    data=rows(path)
    groups=collect(data,jobs(),check)
    if [stable(r) for r in data if r['group']=='original']!=[stable(r) for r in data if r['group']=='repeat']:
        raise ValueError('repeat mismatch')
    t=defaultdict(list)
    for v,g in development().items():
        c,b,e,d,*_=analyze(g)
        t['dev_comparison'].extend(c[-2:])
        t['dev_boundaries'].extend(e)
        t['dev_budgets'].extend(z for z in b if z['budget']=='p20')
    expected={('skew',2,j) for j in (5,6,7)} | {('jpeg',2,6),('low',3,7),('original',6,4),('skew',6,4)}
    recovered={(e['group'],e['packet'],e['right']) for e in t['dev_boundaries']
               if e['guard']!=e['y']==e['new'] and e['new_flag']}
    reg=expected<=recovered
    for v,g in groups.items():
        stats=analyze(g)
        batch=[x for x in data if x['group']==v]
        for name,items in zip(['comparison','budgets','boundaries','documents','review'],stats[:-1],strict=True):
            t[name].extend(items)
        q=triage(batch)
        for r in batch:
            for j,(why,n) in enumerate(zip(r['routes'],r['calls'],strict=True),1):
                t['routes'].append(dict(group=v,packet=r['packet'],page=j,reason=why,calls=n,**r['topics'][j-1],**{'title_'+k:a for k,a in r['signals74'][j-1].items()},area_number=r['evidence'][j-1]['area_number']))
        for status in ('review_now','waiting'):
            t['queue'].extend(q[status])
        if {(x['packet'],x['right']) for x in q['review_now']}!={(x['packet'],x['right']) for x in stats[2] if x['new_flag'] and x['new_p20']}:
            raise ValueError('quota mismatch')
        t['paired'].append(paired(v,stats[-1]))
        times=timing(v,batch)
        t['timing'].extend(times)
        t['gates'].append(dict(qualifies(stats),faster=times[1]['p50_ms']<times[0]['p50_ms']))
    def reread_only(r):
        return dict(check(r),new=r['legacy'])
    for v,g in collect(data,jobs(),reread_only).items():
        c,b,*_=analyze(g)
        t['comparison'].append(dict(c[-1],method='reread_only'))
        t['budgets'].extend(dict(z,method='reread_only') for z in b if z['method']=='new')
    t['changes']=[a for a in t['boundaries'] if a['new']!=a['guard'] and a['group']!='repeat']
    t['outside']=[a for a in t['boundaries'] if a['y']!=a['new'] and not a['new_p20'] and a['group']!='repeat']
    gates=t['gates']
    scans=[z for z in gates if z['group'] in ('low','jpeg','skew')]
    ok=all(all(z[k] for k in ('docs','silent_free','no_more_lost','no_more_pending')) for z in gates)
    def total(method):
        return sum(a['total_ms'] for a in t['timing'] if a['group'] in ('low','jpeg','skew') and a['method']==method)
    summary=dict(scan_time_ratio=round(total('current')/total('prior'),5),repeat=True,regression=reg,scan_gain=any(z['p20_gain']>0 for z in scans),
                 faster_scans=all(z['faster'] for z in scans),automatic_registration=False)
    summary['eligible']=ok and reg and summary['scan_gain'] and total('current')<=1.1*total('prior')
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
