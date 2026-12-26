"""Recount all boundaries and complete spans. No network or model execution."""
import csv
import json
import math
import sys
from itertools import groupby
from pathlib import Path
from statistics import median
from .run import SETS,plan
from .policy import policy
from stage86.audit import spans,table

def summary(rows,docs):
    def n(field):
        return sum(x[field] for x in rows)
    errs=[x for x in rows if x['after']!=x['truth']]
    missed=sum(not x['after'] for x in errs)
    silent=sum(not x['review'] for x in errs)
    multi=[x for x in docs if x['pages']>1]
    return dict(edges=len(rows),errors_before=n('error_before'),errors=len(errs),
        fixed=n('fixed'),lost=n('lost'),over=len(errs)-missed,missed=missed,
        flags_before=n('old_review'),flags=n('review'),priority=n('priority'),
        silent_before=sum(not x['old_review'] and x['error_before'] for x in rows),
        silent=silent,outside_before=sum(not x['priority'] and x['error_before'] for x in rows),
        outside=sum(not x['priority'] for x in errs),
        docs=len(docs),exact_before=sum(x['old_exact'] for x in docs),
        exact=sum(x['exact'] for x in docs),multi=len(multi),
        multi_before=sum(x['old_exact'] for x in multi),multi_exact=sum(x['exact'] for x in multi))

def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]

def baseline(name):
    if name=='external':
        return None
    d='96' if name=='dev94' else '100'
    with (plan.R.parent/d/'boundaries.csv').open(encoding='utf-8-sig') as f:
        return {(x['condition'],int(x['packet']),int(x['right'])):
                (int(x['split']),x['blocked']=='True',int(x['rank'] or 0)) for x in csv.DictReader(f)}

def audit(name,folder):
    spec=SETS[name]
    data=read(folder/'decisions.jsonl')
    packets=read(folder/'trace.jsonl')
    hist=baseline(name)
    rows,docs=[],[]
    details={}
    for out, (v,tasks), (w,batch) in zip(data,groupby(spec.jobs(),lambda t:t[0]),
                                          groupby(packets,lambda x:x['group']),strict=True):
        batch=list(batch)
        if out['group']!=v or w!=v:
            raise ValueError('misordered conditions')
        raw=out['rows']
        if policy([dict(x,blocked=x['old_review'],shortlist=x['priority'],split=x['before'],
                        signal=signal) for x,signal in zip(raw,signals(batch),strict=True)],batch)!=raw:
            raise ValueError('policy mismatch')
        positions=sorted(x['rank'] for x in raw if x['rank'] is not None)
        if positions!=list(range(1,len(positions)+1)):
            raise ValueError('invalid priority')
        cursor=iter(raw)
        here,volumes=[],[]
        for (_,i,s,g),p in zip(tasks,batch,strict=True):
            truth=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            if p['packet']!=i or len(p['safe'])!=len(truth) or len(p['evidence'])!=len(truth):
                raise ValueError('trace alignment')
            issuer=s['issuers'][i-1]
            b=[]
            for right,y in enumerate(truth,2):
                x=next(cursor,None)
                if not x or (x['packet'],x['right'])!=(i,right):
                    raise ValueError('wrong boundary')
                rank=x['rank'] or 0
                if (x['automatic_registration'] is not False or x['old_review']!=bool(rank)
                    or x['priority']!=(0<rank<=len(raw)//5) or x['before']!=p['safe'][right-2]['split']
                    or x['after'] not in (0,1) or not 0<=x['risk']<=1 or x['changed'] and not x['review']):
                    raise ValueError('unsafe record')
                if hist is not None and hist.pop((v,i,right))!=(x['before'],x['old_review'],rank):
                    raise ValueError('baseline drift')
                e=int(y!=x['before'])
                z=int(y!=x['after'])
                b.append(dict(condition=v,issuer=issuer,truth=y,error_before=e,error_after=z,
                              fixed=e*(1-z),lost=z*(1-e),**x))
            here.extend(b)
            a,c=[spans([x[k] for x in b]) for k in ('before','after')]
            for k,rng in zip(g,spans(truth),strict=True):
                d=s['docs'][k]
                volumes.append(dict(condition=v,issuer=issuer,doc=k,title=d['title'],pages=d['pages'],
                                    old_exact=int(rng in a),exact=int(rng in c)))
        if next(cursor,None) is not None:
            raise ValueError('unused decisions')
        details[v]=summary(here,volumes)
        rows.extend(here)
        docs.extend(volumes)
    if hist:
        raise ValueError('missing rows')
    total=summary(rows,docs)
    issuers={k:summary([r for r in rows if r['issuer']==k],[d for d in docs if d['issuer']==k])
             for k in spec.spec()['issuers']}
    timing=dict(pdf_read_and_predict_p50_ms=median(p['ms'] for p in packets),
                evidence_p50_ms=median(p['evidence_ms'] for p in packets),
                policy_batch_p50_ms=median(o['policy_ms'] for o in data))
    if not all(math.isfinite(v) and v>=0 for v in timing.values()):
        raise ValueError('timing')
    ok=total['errors']<total['errors_before'] and not total['lost'] and not total['silent'] and 5*total['flags']<=total['edges']
    return dict(total=total,groups=details,issuers=issuers,timing=timing,
                candidate=ok if name=='external' else None,automatic_registration=False),rows,docs

def signals(batch):
    from stage100.policy import signals as get
    for p in batch:
        for i in range(len(p['safe'])):
            yield get(p,i)

def verify(name,folder,write=False):
    report,rows,docs=audit(name,folder)
    for filename,blob in [('result.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n'),
                          ('boundaries.csv','\ufeff'+table(rows)),('documents.csv','\ufeff'+table(docs))]:
        file=folder/filename
        if write:
            with file.open('x',encoding='utf-8',newline='') as f:
                f.write(blob)
        elif file.read_bytes()!=blob.encode():
            raise ValueError('recount failed '+filename)
    print(name,report['total'])

if __name__=='__main__':
    if len(sys.argv)==1:
        for name in SETS:
            verify(name,plan.R/name)
    else:
        verify(sys.argv[1],Path(sys.argv[2]),'--write' in sys.argv)
