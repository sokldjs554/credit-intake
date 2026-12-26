"""Independent recount from stored proposals. No OCR, model loading or network."""
from collections import Counter
from itertools import groupby
import json
import random
from statistics import median
from stage86.audit import spans,table
from stage95 import plan as old
from . import plan

R=plan.R
METHODS=('original','prior95','learned','rank')


def read(path):
    return list(map(json.loads,path.read_text().splitlines()))


def covered(row,method,k):
    return row[method] is not None and row[method]<=k


def summary(rows,docs):
    errors=[x for x in rows if x['error']]
    return dict(edges=len(rows),errors=len(errors),over=sum(x['split'] for x in errors),
                missed=sum(1-x['split'] for x in errors),
                previous_flags=sum(x['flag'] for x in rows),
                flags=sum(x['blocked'] for x in rows),
                silent=sum(not x['blocked'] for x in errors),
                before_silent=sum(not x['flag'] for x in errors),
                reviewed=sum(x['shortlist'] for x in rows),
                outside={k:sum(not x['seen_'+k] for x in errors) for k in METHODS},
                gained=sum(x['shortlist'] and not x['seen_original'] for x in errors),
                lost=sum(x['seen_original'] and not x['shortlist'] for x in errors),
                docs=len(docs),exact=sum(d['exact'] for d in docs),
                multi=sum(d['pages']>1 for d in docs),
                multi_exact=sum(d['exact'] for d in docs if d['pages']>1))


def audit(path,spec):
    rows,docs=[],[]
    groups={}
    times=[]
    for observed,(v,tasks) in zip(read(path),groupby(spec.jobs(),key=lambda t:t[0]),strict=True):
        batch=observed['rows']
        if observed['group']!=v:
            raise ValueError('wrong condition')
        n=len(batch)
        k=n//5
        for method in METHODS:
            ranks=sorted(r[method] for r in batch if r[method] is not None)
            if ranks!=list(range(1,len(ranks)+1)):
                raise ValueError('duplicate or missing rank')
        tasks=list(tasks)
        if len(observed["packet_ms"])!=len(tasks):
            raise ValueError('packet count')
        lookup={(x['packet'],x['right']):x for x in batch}
        if len(lookup)!=n:
            raise ValueError('duplicate')
        a,b=[],[]
        for (_,i,s,g),(idx,ms) in zip(tasks,observed['packet_ms'],strict=True):
            if i!=idx or not 0<ms<1e7:raise ValueError('timing alignment')
            times.append(ms)
            truth=sum(([1]+[0]*(s['docs'][key]['pages']-1) for key in g),[])[1:]
            block=[]
            for j,t in enumerate(truth,2):
                x=lookup.pop((i,j))
                if (x['automatic_registration'] or x['flag'] and not x['blocked']
                    or x['blocked']!=(x['rank'] is not None)
                    or x['flag']!=(x['original'] is not None)
                    or x['shortlist']!=covered(x,'rank',k)
                    or x['split'] not in (0,1)):
                    raise ValueError('unsafe queue')
                seen={'seen_'+m:covered(x,m,k) for m in METHODS}
                block.append(dict(condition=v,issuer=s['issuers'][i-1],truth=t,error=int(x['split']!=t),**x,**seen))
            a.extend(block)
            predicted=spans([x['split'] for x in block])
            for key,span in zip(g,spans(truth),strict=True):
                d=s['docs'][key]
                b.append(dict(condition=v,issuer=d['issuer'],doc=key,title=d['title'],
                              pages=d['pages'],exact=int(span in predicted)))
        if lookup or sum(x['shortlist'] for x in a)>k:
            raise ValueError('extra decision or over budget')
        groups[v]=summary(a,b)
        rows.extend(a)
        docs.extend(b)
    issuers=spec.spec()['issuers']
    by_org={name:summary([r for r in rows if r['issuer']==name],
                         [d for d in docs if d['issuer']==name]) for name in issuers}
    rng=random.Random(100)
    sample=list(by_org.values())
    deltas=[]
    for _ in range(5000):
        picks=rng.choices(sample,k=len(sample))
        deltas.append(100*sum(x['gained']-x['lost'] for x in picks)/sum(x['edges'] for x in picks))
    ci=[round(sorted(deltas)[i],4) for i in [124,4874]]
    return dict(total=summary(rows,docs),groups=groups,issuers=by_org,
                delta_pp_interval=ci,packets=len(times),p50_ms=median(times)),rows,docs


def vision(path,truth,required):
    groups={}
    for x in read(path):
        key=x['packet'],x['right']
        raw=x['raw'].strip()
        if not x['finite'] or not all(x['finite']) or not x['ids']:
            raise ValueError('invalid generation')
        if x['answer']!=(raw if raw in ('START','CONTINUE') else 'UNKNOWN'):
            raise ValueError('label')
        subset=groups.setdefault(x['view'],{})
        if key in subset or key not in required:raise ValueError('pair identity')
        subset[key]=x
    if set(groups)!={'full','detail'} or any(set(v)!=required for v in groups.values()):
        raise ValueError('missing view')
    report={}
    for view,items in groups.items():
        answers={k:x['answer'] for k,x in items.items()}
        correct=sum(a==('START' if truth[k] else 'CONTINUE') for k,a in answers.items())
        hold=sum(a=='UNKNOWN' for a in answers.values())
        report[view]=dict(n=len(items),correct=correct,hold=hold,wrong=len(items)-correct-hold,
                          status=dict(Counter(x['status'] for x in items.values())),
                          median_ms=median(x['ms'] for x in items.values()))
    return report


def outputs():
    files={}
    for folder,spec in [(R.parent/'96',old),(R,plan)]:
        report,rows,docs=audit(folder/'proposals.jsonl',spec)
        orig=[x for x in rows if x['condition']=='original']
        truth={(x['packet'],x['right']):x['truth'] for x in orig}
        if spec is old:
            prev=read(R.parent/'95/gpu93/cpu-trace.jsonl')
            expected={(x['packet'],x['right']) for x in prev}|{(11,9)}
            trace=R.parent/'97/paired.jsonl'
            full={(r['packet'],r['right']):r for r in read(trace) if r['view']=='full'}
            if any(full[x['packet'],x['right']]['pixels']!=x['pixels'] for x in prev):
                raise ValueError('changed development inputs')
        else:
            expected=set(map(tuple,read(folder/'proposals.jsonl')[0]['picks']))
            trace=R/'vlm.jsonl'
        report['vlm']=vision(trace,truth,expected)
        files[folder/'result.json']=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode()
        files[folder/'boundaries.csv']=table(rows).encode('utf-8-sig')
        files[folder/'documents.csv']=table(docs).encode('utf-8-sig')
    return files


if __name__=='__main__':
    import sys
    for path,data in outputs().items():
        if '--write' in sys.argv:
            path.write_bytes(data)
        elif path.read_bytes()!=data:
            raise ValueError(path)
        if path.suffix=='.json':
            print(path.parent.name,json.loads(data)['total'])
