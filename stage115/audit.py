"""Recompute paired decisions and metrics. The scoring inputs are never model inputs."""
from collections import defaultdict
from itertools import groupby
from pathlib import Path
import json
import sys
from stage86.audit import table,spans
from stage110.audit import SPECS,paths,R as PREV,read
from . import plan
from .policy import apply

R=plan.R


def metrics(rows,docs):
    result=dict(edges=len(rows),documents=len(docs),multi=sum(x['pages']>1 for x in docs))
    for key in ('old','net','learned','split'):
        errors=[x for x in rows if x[key]!=x['truth']]
        score=dict(errors=len(errors),over=sum(x[key] for x in errors),
                   miss=sum(not x[key] for x in errors),exact=sum(x[key] for x in docs),
                   multi_exact=sum(x[key] for x in docs if x['pages']>1),
                   fixed=sum(x[key]==x['truth']!=x['old'] for x in rows),
                   lost=sum(x['old']==x['truth']!=x[key] for x in rows))
        if key in ('old','split'):
            q='before_flag' if key=='old' else 'flag'
            score.update(alerts=sum(x[q] for x in rows),silent=sum(not x[q] for x in errors),
                         correct_flagged=sum(x[q] and x[key]==x['truth'] for x in rows))
        result[key]=score
    result.update(released=sum(x['release'] for x in rows),
                  removed_errors=sum(x['release'] and x['old']!=x['truth'] for x in rows),
                  outside=sum((not x['flag'] or x['overflow']) and x['split']!=x['truth'] for x in rows),
                  overflow=sum(x['overflow'] for x in rows))
    return result


def expand(name,directory):
    spec=plan if name=='new' else SPECS[name]
    path=directory/'trace.jsonl' if name=='new' else paths(name,PREV/name)[0]
    trace=read(path)
    inputs={}
    for r,(v,i,s,g) in zip(trace,spec.jobs(),strict=True):
        if (v,i)!=(r['group'],r['packet']) or (v,i) in inputs:
            raise ValueError('order')
        inputs[v,i]=(r,s,g)
    todo={(v,i,k) for v,i in inputs for k in ('single','batch')}
    edges,docs=[],[]
    for batch in read(directory/'inference.jsonl'):
        mode,v=batch['mode'],batch['group']
        items=batch['rows']
        packets=list(dict.fromkeys(x['packet'] for x in items))
        expected=[i for group,i in inputs if v==group]
        if mode=='single':
            if len(packets)!=1:raise ValueError('packet count')
        elif packets not in ([expected[:2],expected[2:]] if name=='new' else [expected]):
            raise ValueError('cohort')
        lookup={(x['packet'],x['right']):x for x in items}
        if len(items)!=len(lookup):raise ValueError('duplicate')
        for i in packets:
            todo.remove((v,i,mode))
            r,s,g=inputs[v,i]
            org=s['issuers'][i-1]
            group=('primary' if i<=2 else 'related') if name=='new' else name
            meta=dict(cohort=group,mode=mode,condition=v,issuer=org)
            labels=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            block=[]
            for j,t in enumerate(labels,2):
                x=lookup.pop((i,j))
                if x['automatic_registration'] or (x['protected'] or x['old']!=x['split']) and not x['flag']:
                    raise ValueError('safety invariant')
                if x['release']!=(x['before_flag'] and not x['flag']):
                    raise ValueError('unexplained change')
                block.append(dict(**meta,truth=t,**x))
            cuts={k:spans([x[k] for x in block]) for k in ('old','net','learned','split')}
            for doc,area in zip(g,spans(labels),strict=True):
                info=s['docs'][doc]
                docs.append(dict(**meta,packet=i,doc=doc,title=info['title'],pages=info['pages'],
                                 **{k:int(area in z) for k,z in cuts.items()}))
            edges.extend(block)
        if lookup:raise ValueError('extra')
    if todo:raise ValueError('incomplete modes')
    return edges,docs


def report(name,directory,write=False):
    edges,docs=expand(name,directory)
    result={}
    for cohort in sorted({x['cohort'] for x in edges}):
        out=result[cohort]={}
        for mode in ('single','batch'):
            def select(seq):
                return [x for x in seq if x['mode']==mode and x['cohort']==cohort]
            r,d=map(select,(edges,docs))
            z=out[mode]=metrics(r,d)
            for field in ('issuer','condition'):
                z[field]={k:metrics([x for x in r if x[field]==k],[x for x in d if x[field]==k])
                          for k in sorted({x[field] for x in r})}
            print(cohort,mode,z['edges'],[z[k]['errors'] for k in ('old','net','learned','split')],
                  z['old']['alerts'],z['split']['alerts'],z['split']['silent'])
    for f,txt in [('result.json',json.dumps(result,ensure_ascii=False,indent=2)+'\n'),
                  ('boundaries.csv','\ufeff'+table(edges)),('documents.csv','\ufeff'+table(docs))]:
        path=directory/f
        if write:
            with path.open('xb') as fp:fp.write(txt.encode())
        elif path.read_bytes()!=txt.encode():
            raise ValueError('comparison failed '+f)


if __name__=='__main__':
    if len(sys.argv)>1:
        report(sys.argv[1],Path(sys.argv[2]),'--write' in sys.argv)
    else:
        for dataset in [*SPECS,'new']:
            report(dataset,R/dataset)
