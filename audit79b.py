"""Independent confirmation reports. The original cohort now serves only for development."""
from collections import defaultdict
from statistics import median
from pathlib import Path
from math import isfinite
import json,sys
from audit79 import check,development,collect,rows,table,paired,analyze,stable,qualifies
from stage79.plan import R as old,jobs as original
from stage79b.plan import R,jobs
from stage79b.policy import refine
from stage79b.budget import triage

def score(data,expected,t,prefix=''):
    def validate(r):
        before=check(dict(r,new=r['first79']))
        if refine(r)!=r['new']:
            raise ValueError('unexpected decision')
        for a,b in zip(r['first79'],r['new'],strict=True):
            if a['review'] and not b['review']:
                raise ValueError('review dropped')
            if b['decision']!=(None if b['review'] else b['split']):
                raise ValueError('invalid decision')
        return dict(before,new=r['new'])
    groups=collect(data,expected,validate)
    for v,packets in groups.items():
        batch=[r for r in data if r['group']==v]
        stats=analyze(packets)
        t[prefix+'paired'].append(paired(v,stats[-1]))
        t[prefix+'gates'].append(qualifies(stats))
        t[prefix+'documents'].extend(stats[3])
        for key,name in [('prior78','78'),('first79','79'),('new','79b')]:
            stream=[dict(r,new=r[key]) for r in batch]
            q=triage(stream)
            picked={(x['packet'],x['right']) for x in q['review_now']}
            order={(x['packet'],x['right']):x['rank'] for x in q['review_now']+q['waiting']}
            if key=='new':
                t[prefix+'queue'].extend(q['review_now']+q['waiting'])
            count=waiting=silent=lost=fixed=0
            correct=multi=0
            for meta,seq,docs in packets:
                i=meta['packet']
                r=batch[i-1]
                truth=[0]
                for d in docs:
                    truth.append(truth[-1]+d['pages'])
                bounds=[0]+[j for j,a in enumerate(r[key],1) if a['split']]+[truth[-1]]
                intervals=set(zip(bounds,bounds[1:]))
                for d,x,y in zip(docs,truth,truth[1:]):
                    hit=(x,y) in intervals
                    correct+=hit
                    multi+=hit and d['pages']>1 and d['kind']=='application'
                for j,(a,b) in enumerate(zip(r[key],r['prior78'],strict=True),2):
                    y=int(j-1 in truth)
                    rank=order.get((i,j))
                    err=a['split']!=y
                    count+=err
                    silent+=err and not a['review']
                    waiting+=err and a['review'] and (i,j) not in picked
                    lost+=err and b['split']==y
                    fixed+=not err and b['split']!=y
                    item=dict(**meta,right=j,method=name,y=y,split=a['split'],error=int(err),
                        marked=int(a['review']),rank=rank,priority=a['priority'],
                        inside=int((i,j) in picked),reason=a['reason'],flags='|'.join(a['flags']))
                    t[prefix+'boundaries'].append(item)
                    if err and (i,j) not in picked:
                        t[prefix+'outside'].append(item)
            if key!='first79':
                label='new' if key=='new' else 'guard'
                z=next(b for b in stats[1] if b['method']==label and b['budget']=='p20')
                c=next(b for b in stats[0] if b['method']==label)
                if (z['unmarked'],c['exact_docs'],c['multi_exact'],c['unmarked'])!=(silent+waiting,correct,multi,silent):
                    raise ValueError('recount failed')
            t[prefix+'comparison'].append(dict(group=v,method=name,capacity=q['capacity'],errors=count,
                waiting=waiting,silent=silent,outside=waiting+silent,marked=len(order),lost=lost,fixed=fixed,
                exact=correct,multi=multi))
            if not prefix:
                times=[r['elapsed_ms'][name] for r in batch]
                if not all(isfinite(x) and x>0 for x in times):
                    raise ValueError('invalid time')
                t['timing'].append(dict(group=v,method=name,p50_ms=round(median(times),3),total_ms=round(sum(times),3)))

def build(path=R/'output.jsonl'):
    t=defaultdict(list)
    data=rows(path)
    score(data,list(jobs()),t)
    prior=rows(old/'output.jsonl')
    for r in prior:
        r['first79']=r['new']
        r['new']=refine(r)
    score(prior,list(original()),t,'dev_')
    regression=True
    for tag in ('76','77','78'):
        for r in development(tag)[0]:
            new=refine(dict(r,first79=r['new']))
            regression &= all(a['split']==b['split'] for a,b in zip(r['new'],new,strict=True))
    repeat=[stable(r) for r in data if r['group']=='original']==[stable(r) for r in data if r['group']=='repeat']
    ok=all(all(v for k,v in g.items() if k not in ('group','p20_gain')) for g in t['gates'])
    totals={m:round(sum(a['total_ms'] for a in t['timing'] if a['group'] in ('jpeg','low','skew') and a['method']==m),3) for m in ('78','79','79b')}
    ok &= all(x['lost']==0 for x in t['comparison'] if x['method']=='79b')
    gain=any(g['p20_gain']>0 for g in t['gates'])
    summary=dict(repeat=repeat,regression=regression,scan_ms=totals,quality=ok,
        eligible=ok and repeat and regression and gain and totals['79b']<=1.15*totals['78'],automatic_registration=False)
    out={k+'.csv':table(v) for k,v in t.items() if v}
    out.setdefault('outside.csv',out['boundaries.csv'].splitlines()[0]+'\n')
    out['summary.json']=json.dumps(summary,indent=2)+'\n'
    return out

if __name__=='__main__':
    outputs=build(Path(sys.argv[1]))
    folder=Path(sys.argv[2])
    folder.mkdir(exist_ok=True)
    for name,result in outputs.items():
        with (folder/name).open('x',encoding='utf8',newline='') as f:
            f.write(result)
    print(outputs['summary.json'])
