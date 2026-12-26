"""Score outputs only after decisions, one observation per page gap per condition."""
from pathlib import Path
from importlib import import_module
import json,sys
from stage86.audit import spans,table
from . import plan


def read(p):
    return [json.loads(s) for s in p.read_text().splitlines()]


def aligned(stage,d):
    spec=import_module('stage'+stage+'.plan')
    src=spec.R/'new' if stage!='119' else d
    batches=read(d/'legacy.jsonl')
    base=[x for x in batches if x['mode']=='single']
    seen=set()
    for (v,i,s,g),a,b,c in zip(spec.jobs(),read(d/'visual.jsonl'),read(src/'trace.jsonl'),base,strict=True):
        if (v,i) in seen or (v,i)!=(a['group'],a['packet']) or (v,i)!=(b['group'],b['packet']) or v!=c['group']:
            raise ValueError('order mismatch')
        seen.add((v,i))
        if not all(r['packet']==i for r in c['rows']):raise ValueError('mixed packets')
        yield v,i,s,g,a['scores'],b,c['rows']


def audit(stage,d):
    from .policy import route
    edges,docs=[],[]
    for v,i,s,g,signal,row,prior in aligned(stage,d):
        out=route(signal,row,prior)
        without=route(signal,row,prior,transfer=False)
        for candidate,control in zip(out,without,strict=True):
            candidate.update(no_transfer=control['split'],control_flag=control['flag'])
        meta=dict(cohort=('fresh' if i<=3 else 'related' if i<=7 else 'seen') if stage=='119' else 'dev',
                  issuer=s['issuers'][i-1],condition=v,packet=i)
        truth=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
        for t,y in zip(truth,out,strict=True):
            if y['automatic_registration'] or (y['protected'] or y['old']!=y['split']) and not y['flag']:
                raise ValueError('unsafe result')
            edges.append(dict(**meta,truth=t,**y))
        cuts={k:spans([e[k] for e in out]) for k in ('old','net','fused','no_transfer','split')}
        for key,span in zip(g,spans(truth),strict=True):
            a=s['docs'][key]
            docs.append(dict(**meta,key=key,title=a['title'],pages=a['pages'],
                             **{k:int(span in values) for k,values in cuts.items()}))
    return edges,docs


def metric(e,d):
    out=dict(edges=len(e),starts=sum(x['truth'] for x in e),documents=len(d),multi=sum(x['pages']>1 for x in d))
    for k in ('old','net','fused','no_transfer','split'):
        bad=[x for x in e if x['truth']!=x[k]]
        z=out[k]=dict(errors=len(bad),over=sum(x[k] for x in bad),miss=sum(1-x[k] for x in bad),
                      fixed=sum(x['old']!=x['truth']==x[k] for x in e),lost=sum(x['old']==x['truth']!=x[k] for x in e),
                      exact=sum(x[k] for x in d),multi_exact=sum(x[k] for x in d if x['pages']>1))
        if k in ('old','split'):
            f='before_flag' if k=='old' else 'flag'
            z.update(alerts=sum(x[f] for x in e),silent=sum(not x[f] for x in bad),
                     correct_flagged=sum(x[f] and x['truth']==x[k] for x in e),
                     outside=sum(not x['priority' if k=='split' else 'old_priority'] for x in bad))
    out.update(released=sum(x['release'] for x in e),
               removed_errors=sum(x['release'] and x['old']!=x['truth'] for x in e))
    return out


def report(stage,d,write=False):
    edges,docs=audit(stage,d)
    result={'all':metric(edges,docs)}
    for field in ('cohort','issuer','condition'):
        result[field]={k:metric([x for x in edges if x[field]==k],[x for x in docs if x[field]==k])
                       for k in sorted({x[field] for x in edges})}
    if stage=='119':
        a=result['cohort']['fresh']
        ok=all(a['split'][k]<a['old'][k] for k in ('over','miss'))
        for z in result['cohort'].values():
            p,q=z['old'],z['split']
            ok &= (q['correct_flagged']<p['correct_flagged'] and not q['lost'] and not z['removed_errors']
                   and q['silent']<=p['silent'])
        result['decision']='consider' if ok else 'keep_previous'
    for name,value in [('boundaries.csv','\ufeff'+table(edges)),('documents.csv','\ufeff'+table(docs)),
                       ('result.json',json.dumps(result,ensure_ascii=False,indent=2)+'\n')]:
        if write:
            with (d/name).open('xb') as f:f.write(value.encode())
        elif (d/name).read_bytes()!=value.encode():raise ValueError(name)
    for k,z in result['cohort'].items():
        print(k,z['edges'],*[z[m]['errors'] for m in ('old','net','fused','no_transfer','split')],z['split']['alerts'],z['removed_errors'])


if __name__=='__main__':
    report(sys.argv[1],Path(sys.argv[2]),'--write' in sys.argv)
