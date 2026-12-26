"""Recompute scores from frozen outputs and exact document ranges, by source and condition."""
import json
import sys
from pathlib import Path
from stage86.audit import spans,table
from stage110.audit import read,SPECS
from stage115 import plan as previous
from stage115.audit import metrics
from . import plan
from .policy import combine

R=plan.R


def compute(name,directory,*,test_plan=plan,judge=None):
    spec=test_plan if name=='new' else previous if name=='trial' else SPECS[name]
    source=directory if name=='new' else previous.R/('new' if name=='trial' else name)
    frames={}
    for v,(cond,i,s,g) in zip(read(directory/'visual.jsonl'),spec.jobs(),strict=True):
        if (v['group'],v['packet'])!=(cond,i) or (cond,i) in frames:
            raise ValueError('frame order')
        frames[cond,i]=v['outputs'],s,g
    todo={(k,i,m) for k,i in frames for m in ('batch','single')}
    rows,docs=[],[]
    for batch in read(source/'inference.jsonl'):
        mode,v=batch['mode'],batch['group']
        packets=sorted({r['packet'] for r in batch['rows']})
        if mode=='single' and len(packets)!=1:
            raise ValueError('wrong group size')
        visual={(i,j):a for i in packets for j,a in enumerate(frames[v,i][0],2)}
        items=combine(batch['rows'],visual) if judge is None else judge(batch,visual,packets)
        for i in packets:
            todo.remove((v,i,mode))
            _,s,g=frames[v,i]
            cohort=('primary' if i<=2 else 'other') if name=='new' else name
            prefix=dict(cohort=cohort,mode=mode,condition=v,issuer=s['issuers'][i-1])
            labels=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            edges=[]
            for j,t in enumerate(labels,2):
                x=items.pop((i,j))
                if x['automatic_registration'] or (x['protected'] or x['old']!=x['split']) and not x['flag']:
                    raise ValueError('unsafe')
                edges.append(dict(**prefix,truth=t,**x))
            cuts={k:spans([e[k] for e in edges]) for k in ('old','net','learned','split')}
            for k,span in zip(g,spans(labels),strict=True):
                d=s['docs'][k]
                docs.append(dict(**prefix,packet=i,doc=k,title=d['title'],pages=d['pages'],
                                 **{key:int(span in values) for key,values in cuts.items()}))
            rows.extend(edges)
        if items:raise ValueError('extra proposals')
    if todo:raise ValueError('incomplete')
    return rows,docs


def report(name,directory,write=False,outdir=None,**kwargs):
    rows,docs=compute(name,directory,**kwargs)
    result={}
    for cohort in sorted({x['cohort'] for x in rows}):
        out=result[cohort]={}
        for mode in ('single','batch'):
            r,d=([x for x in seq if x['mode']==mode and x['cohort']==cohort] for seq in (rows,docs))
            z=out[mode]=metrics(r,d)
            for field in ('issuer','condition'):
                z[field]={k:metrics([x for x in r if x[field]==k],[x for x in d if x[field]==k])
                          for k in sorted({x[field] for x in r})}
            print(cohort,mode,z['edges'],[z[k]['errors'] for k in ('old','net','learned','split')],
                  z['old']['alerts'],z['split']['alerts'],z['split']['silent'],z['removed_errors'])
    for f,txt in [('result.json',json.dumps(result,ensure_ascii=False,indent=2)+'\n'),
                  ('boundaries.csv','\ufeff'+table(rows)),('documents.csv','\ufeff'+table(docs))]:
        path=(outdir or directory)/f
        if write:
            with path.open('xb') as fp:fp.write(txt.encode())
        elif path.read_bytes()!=txt.encode():
            raise ValueError('comparison failed '+f)


if __name__=='__main__':
    if len(sys.argv)>1:
        report(sys.argv[1],Path(sys.argv[2]),'--write' in sys.argv)
    else:
        for dataset in ('dev94','dev100','dev105','external','trial','new'):
            report(dataset,R/dataset)
