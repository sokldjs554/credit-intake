"""Recompute all proposals from frozen traces, then join the gold page ranges."""
from itertools import groupby
from pathlib import Path
from statistics import median
import json
import sys

from stage86.audit import table,spans
from stage105.run import SETS
from stage105.audit import read
from .policy import schedule,key
from . import plan,branch

R=plan.R
DEV={'dev94':SETS['dev94'],'dev100':SETS['dev100'],'dev105':SETS['external']}
SPECS={**DEV,'external':plan,'branch':branch}


def counts(rows,docs):
    def total(k):
        return sum(x[k] for x in rows)
    errors=[x for x in rows if x['error']]
    return dict(edges=len(rows),wrong_before=total('before'),wrong=len(errors),
                over=sum(x['split'] for x in errors),miss=sum(1-x['split'] for x in errors),
                fixed=total('fixed'),lost=total('lost'),
                alerts_before=total('old_flag'),alerts=total('flag'),removed=total('removed'),
                overflow=total('overflow'),priority=total('priority'),
                silent_before=sum(x['before'] and not x['old_flag'] for x in rows),
                silent=sum(not x['flag'] for x in errors),
                outside=sum(not x['priority'] for x in errors),
                naive_silent=sum(x['before'] and not x['old_priority'] for x in rows),
                naive_flags=total('old_priority'),
                docs=len(docs),exact_before=sum(d['baseline'] for d in docs),
                exact=sum(d['exact'] for d in docs),
                multi=sum(d['pages']>1 for d in docs),
                multi_before=sum(d['baseline'] for d in docs if d['pages']>1),
                multi_exact=sum(d['exact'] for d in docs if d['pages']>1))


def paths(name,folder):
    root=folder
    if name in DEV:
        root=R.parent/'105'/('external' if name=='dev105' else name)
    return root/'trace.jsonl',root/'decisions.jsonl',folder/'candidate.jsonl'


def compute(name,folder):
    spec=SPECS[name]
    trace,base,new=map(read,paths(name,folder))
    blocks=groupby(trace,key=lambda r:r['group'])
    expected=groupby(spec.jobs(),key=lambda t:t[0])
    rows,docs,groups=[],[],{}
    for (v,ts),(w,packets),prev,now in zip(expected,blocks,base,new,strict=True):
        batch=list(packets)
        if not v==w==prev['group']==now['group']:
            raise ValueError('wrong condition')
        if schedule(batch,prev['rows'])!=now['rows']:
            raise ValueError('policy drift')
        candidates={key(x):x for x in now['rows']}
        edges,forms=[],[]
        for (_,i,s,g),r in zip(ts,batch,strict=True):
            if r['packet']!=i:
                raise ValueError('misaligned packet')
            labels=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            org=s['issuers'][i-1]
            block=[]
            for j,t in enumerate(labels,2):
                x=candidates.pop((i,j))
                if x['automatic_registration'] or (x['mandatory'] and not x['flag']):
                    raise ValueError('unsafe decision')
                b=int(t!=x['old'])
                e=int(t!=x['split'])
                idx=j-2
                block.append(dict(condition=v,issuer=org,truth=t,before=b,error=e,fixed=b*(1-e),
                    lost=e*(1-b),prior78=r['prior78'][idx]['split'],start=r['safe'][idx]['start'],
                    trigger=r['safe'][idx]['reason'],sparse=r['signs'][j-1]['sparse'],**x))
            old,newspans=[spans([x[k] for x in block]) for k in ('old','split')]
            for k,span in zip(g,spans(labels),strict=True):
                d=s['docs'][k]
                forms.append(dict(condition=v,issuer=org,doc=k,title=d['title'],pages=d['pages'],
                                  baseline=int(span in old),exact=int(span in newspans)))
            edges.extend(block)
        if candidates:
            raise ValueError('surplus rows')
        total=counts(edges,forms)
        total['capacity']=len(edges)//5
        if total['alerts']-total['overflow']>total['capacity']:
            raise ValueError('missing overflow')
        groups[v]=total
        rows.extend(edges)
        docs.extend(forms)
    total=counts(rows,docs)
    orgs={o:counts([x for x in rows if x['issuer']==o],[d for d in docs if d['issuer']==o])
          for o in sorted({x['issuer'] for x in rows})}
    ok=(total['wrong']<total['wrong_before'] and not total['lost'] and not total['silent']
        and not total['overflow'])
    return dict(total=total,groups=groups,issuers=orgs,eligible=ok if name=='external' else None,
                automatic_registration=False,policy_p50_batch_ms=median(r['ms'] for r in new)),rows,docs


def check(name,folder,write=False):
    report,rows,docs=compute(name,folder)
    for f,data in [('result.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n'),
                   ('boundaries.csv','\ufeff'+table(rows)),('documents.csv','\ufeff'+table(docs))]:
        path=folder/f
        if write:
            with path.open('xb') as target:
                target.write(data.encode())
        elif path.read_bytes()!=data.encode():
            raise ValueError('output mismatch '+f)
    print(name,report['total'])


if __name__=='__main__':
    if len(sys.argv)==1:
        for k in SPECS:
            check(k,R/k)
    else:
        check(sys.argv[1],Path(sys.argv[2]),'--write' in sys.argv)
