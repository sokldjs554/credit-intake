"""Offline re-score without access to full images or text. guard=72B, new=73."""
import json,sys
from collections import defaultdict
from pathlib import Path
from statistics import median
from math import isfinite
from audit71 import analyze,collect,paired,qualifies,rows,table
from audit72b import checks as verify,R as old,jobs as recent,regress,first,oldjobs
from stage72.policy import decide
from stage72b.policy import refine
from stage73.policy import SKIP,propose,select
from stage73.plan import R,jobs
from stage73.budget import triage

def check(r,protect=True):
    base=verify(dict(r,**r['baseline']))
    if select(r,protect)!=r['routes']:
        raise ValueError('routing')
    for why,n,q in zip(r['routes'],r['calls'],r['evidence'],strict=True):
        if n not in (0,1,2) or (n==0)!=(why in SKIP) or (n==0)!=(q['mode']=='skipped'):
            raise ValueError('unexpected OCR count')
        if not n and (q['band_number'] or q['area_number']):
            raise ValueError('stale read')
    if decide(r)!=r['a72'] or refine(r)!=r['selected'] or propose(r,r['selected'])!=r['new']:
        raise ValueError('selective mismatch')
    return dict(base,guard=r['baseline']['new'],new=r['new'])

def development():
    stored={(tag,v,i):d for tag,v,i,d in rows(R/'dev.jsonl')}
    for tag,src,job in [('71c',regress('d'),oldjobs),('72',regress('a'),first),('72b',rows(old/'output.jsonl'),recent)]:
        data=[];expected=[]
        for r,j in zip(src,job(),strict=True):
            v,i=j[:2]
            if v=='repeat' or tag=='71c' and i not in (1,10):
                continue
            d=stored.pop((tag,v,i))
            r['baseline']={k:r[k] for k in ('evidence','a72','new')}
            r.update(d)
            r.update(a72=decide(r),new=propose(r,r['selected']))
            data.append(r)
            expected.append(j)
        yield tag,collect(data,expected,check)
    if stored:
        raise ValueError('extra records')

def timing(v,batch):
    out=[]
    for label in ['full','current']:
        times=[x[label+'_ms'] for x in batch]
        if not all(isfinite(t) and t>0 for t in times):
            raise ValueError('invalid time')
        full=label=='full'
        n=sum(len(x['calls']) for x in batch)
        redo=sum(len(x['calls']) for x in batch if x['ocr']) if full else sum(k>0 for x in batch for k in x['calls'])
        calls=redo*2 if full else sum(sum(x['calls']) for x in batch)
        vals=[x['baseline'] if full else x for x in batch]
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
    reg=True
    for tag,oldgroups in development():
        for v,g in oldgroups.items():
            c,b,e,d,*_=analyze(g)
            t['dev_comparison'].extend(dict(stage=tag,**z) for z in c[-2:])
            t['dev_boundaries'].extend(dict(stage=tag,**z) for z in e)
            t['dev_budgets'].extend(dict(stage=tag,**z) for z in b if z['budget']=='p20')
            if tag=='71c':
                reg &= all(z['new'] for z in d if z['packet']==1)
            if tag=='72b':
                edge=next(z for z in e if z['packet']==1 and z['right']==(3 if v=='reordered' else 5))
                reg &= edge['new']==0 and edge['new_flag']==1
            if tag=='72' and v=='skew':
                reg &= e[0]['new']==0 and e[0]['new_flag']==1
            if tag=='71c' and v=='skew':
                reg &= all(z['new']==z['new_flag']==1 for z in e if z['packet']==10 and z['right'] in (4,5,6))
    for v,g in groups.items():
        stats=analyze(g)
        batch=[x for x in data if x['group']==v]
        for name,items in zip(['comparison','budgets','boundaries','documents','review'],stats[:-1],strict=True):
            t[name].extend(items)
        q=triage(batch)
        for r in batch:
            for j,(why,n) in enumerate(zip(r['routes'],r['calls'],strict=True),1):
                t['routes'].append(dict(group=v,packet=r['packet'],page=j,reason=why,calls=n,**r['topics'][j-1]))
        for status in ('review_now','waiting'):
            t['queue'].extend(q[status])
        if {(x['packet'],x['right']) for x in q['review_now']}!={(x['packet'],x['right']) for x in stats[2] if x['new_flag'] and x['new_p20']}:
            raise ValueError('quota mismatch')
        t['paired'].append(paired(v,stats[-1]))
        times=timing(v,batch)
        t['timing'].extend(times)
        t['gates'].append(dict(qualifies(stats),faster=times[1]['p50_ms']<times[0]['p50_ms']))
    for name in ['selected_only','rules_full']:
        def ablation(r):
            other=propose(dict(r,evidence=r['baseline']['evidence']),r['baseline']['new'])
            return dict(check(r),new=r['selected'] if name=='selected_only' else other)
        for v,g in collect(data,jobs(),ablation).items():
            c,b,*_=analyze(g)
            t['comparison'].append(dict(c[-1],method=name))
            t['budgets'].extend(dict(z,method=name) for z in b if z['method']=='new')
    t['changes']=[a for a in t['boundaries'] if a['new']!=a['guard'] and a['group']!='repeat']
    t['outside']=[a for a in t['boundaries'] if a['y']!=a['new'] and not a['new_p20'] and a['group']!='repeat']
    gates=t['gates']
    scans=[z for z in gates if z['group'] in ('low','jpeg','skew')]
    ok=all(all(z[k] for k in ('docs','silent_free','no_more_lost','no_more_pending')) for z in gates)
    summary=dict(repeat=True,regression=reg,scan_gain=any(z['p20_gain']>0 for z in scans),
                 faster_scans=all(z['faster'] for z in scans),automatic_registration=False)
    summary['eligible']=ok and reg and summary['scan_gain'] and summary['faster_scans']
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
