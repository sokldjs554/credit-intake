"""Offline checks. Recompute the two policies from their shared inference records."""
from collections import Counter,defaultdict
from pathlib import Path
import json,sys
from audit60 import measure,rows,table,times
from audit67 import bootstrap
from stage67.policy import decide as previous, uncertain
from stage67.plan import jobs as development
from stage68.plan import jobs,R
from stage68.policy import decide,priority
from stage68.review import queue

CONFIG=json.loads((R.parent/'67/policy.json').read_bytes())


def proposals(r,follow=False):
    z=r['z']
    w=[b if uncertain(a,h) else a for a,b,h in zip(z,r['order'],r['h'],strict=True)]
    old=previous(dict(r,w=w),CONFIG)
    new=decide(r)
    initial={}
    if follow:
        from stage68b.policy import decide as confirm
        if new!=r['initial']:
            raise ValueError('68A policy drift')
        initial['initial']=new
        new=confirm(r)
    if old!=r['previous'] or new!=r['candidate']:
        raise ValueError('policy drift')
    for e in old+new+r['legacy']:
        if e['decision']!=(None if e['review'] else e['split']):
            raise ValueError('review bypass')
    return dict(legacy=r['legacy'],raw=[dict(split=int(v>=0),review=False) for v in z],
                prior=old,candidate=new,**initial)


def budget(stream):
    choices=defaultdict(list)
    limits=Counter()
    for r in stream:
        v=r['group']
        limits[v]+=sum(e['review'] for e in r['previous'])
        choices[v].extend((priority(e,z),(r['packet'],j)) for j,(e,z) in
                          enumerate(zip(r['candidate'],r['z'],strict=True)))
    return {v:{i for _,i in sorted(q,key=lambda a:a[0],reverse=True)[:limits[v]]}
            for v,q in choices.items()}


def flip(raw,e,y):
    if e['split']==raw:
        return 'unchanged'
    return 'lost' if raw==y else 'fixed'


def analyze(stream,plans,follow=False):
    matching=budget(stream)
    stats=defaultdict(Counter)
    base={}
    docs,edges,latencies=[],[],defaultdict(list)
    for (v,i,s,g),r in zip(plans,stream,strict=True):
        if (v,i)!=(r['group'],r['packet']):
            raise ValueError('unexpected input order')
        spans=[dict(s['docs'][k],key=k) for k in g]
        issuer=spans[0]['issuer']
        truth=[int(j==0) for d in spans for j in range(d['pages'])][1:]
        if 'y' in r and truth!=r['y']:
            raise ValueError('unexpected development label')
        if v in ('jpeg','low','skew') and r['ocr']!=len(truth)+1:
            raise ValueError('text layer in scan')
        methods=proposals(r,follow)
        if v=='original':
            base[i]=methods.copy()
        if v=='repeat' and base[i]!=methods:
            raise ValueError('unstable proposals')
        for field in ('read_ms','model_ms','extra_ms','prior_extra_ms'):
            latencies[v,field].append(r[field])
        methods['matched']=[dict(split=e['split'],review=(i,j) in matching[v])
                            for j,e in enumerate(methods['candidate'])]
        failures={}
        for m,items in methods.items():
            n,d=measure(spans,items)
            failures[m]=set(d['failed'])
            for j,(e,t) in enumerate(zip(items,truth,strict=True)):
                if m not in ('legacy','raw'):
                    event=flip(methods['raw'][j]['split'],e,t)
                    n[event]+=1
                    n['lost_unmarked']+=int(event=='lost' and not e['review'])
            stats[v,m].update(n)
        for d in spans:
            docs.append(dict(group=v,packet=i,issuer=issuer,key=d['key'],title=d['title'],
                             pages=d['pages'],multi_app=int(d['pages']>1 and d['kind']=='application'),
                             **{k:int(d['key'] not in failures[k]) for k in ('raw','legacy','prior','candidate','initial') if k in methods}))
        for j,(y,e,f) in enumerate(zip(truth,r['previous'],r['candidate'],strict=True)):
            raw=f['raw']
            initial={}
            if follow:
                a=r['initial'][j]
                initial=dict(initial=a['split'],initial_review=int(a['review']))
            edges.append(dict(group=v,packet=i,issuer=issuer,right=j+2,truth=y,raw=raw,**initial,
                              legacy=r['legacy'][j]['split'],legacy_review=int(r['legacy'][j]['review']),
                              prior=e['split'],prior_review=int(e['review']),prior_flip=flip(raw,e,y),
                              prior_reason=e['reason'],candidate=f['split'],review=int(f['review']),
                              flip=flip(raw,f,y),reason=f['reason'],flags='|'.join(f['flags']),
                              decision=f['decision'],matched_review=int((i,j) in matching[v]),
                              unmarked=int(f['split']!=y and not f['review']),
                              numbered=int(r['ctx'][j]['index']),heading=int(r['h'][j]['heading'])))
    summary=[]
    for (v,m),c in stats.items():
        if m=='matched' and c['review']!=stats[v,'prior']['review']:
            raise ValueError('changed review budget')
        unmarked=c['silent']+c['silent_fp']
        passed=c['edges']-c['review']
        summary.append(dict(group=v,method=m,unmarked=unmarked,missed=c['silent'],extra=c['silent_fp'],
                            passed=passed,risk=round(unmarked/passed,6) if passed else None,
                            **{k:(None if k in ('lost','fixed','lost_unmarked') and m=='legacy' else c[k])
                               for k in 'lost fixed lost_unmarked review edges fn fp exact_docs docs multi_exact multi multi_hit multi_doc exact_packet packets'.split()}))
    timing=[dict(group=v,metric=k,**times(xs)) for (v,k),xs in latencies.items()]
    return summary,edges,docs,timing


def decision(stats):
    idx={(r['group'],r['method']):r for r in stats}
    gate={}
    for v in ('original','reordered','jpeg'):
        c,p,b=(idx[v,k] for k in ('candidate','prior','legacy'))
        gate[v]=dict(unmarked=c['unmarked']==0,budget=10*c['review']<=3*c['edges'],
                     no_more_losses=c['lost']<=p['lost'],
                     docs=c['exact_docs']>=max(b['exact_docs'],p['exact_docs']),
                     apps=c['multi_exact']>=max(b['multi_exact'],p['multi_exact']))
    return dict(gate=gate,eligible=all(all(g.values()) for g in gate.values()),automatic_registration=False)


def build(folder=R):
    stream=rows(folder/'output.jsonl')
    stats,edges,docs,timing=analyze(stream,jobs())
    dev=[dict(r,packet=r['i']) for r in rows(R/'dev.jsonl')]
    ds,de,_,_=analyze(dev,(p for p in development() if p[0] in ('original','reordered') and len(p[3])>=2))
    return {'comparison.csv':table(stats),'boundaries.csv':table(edges),'documents.csv':table(docs),
            'review.csv':table(list(queue(stream))),'paired.csv':bootstrap(docs),'timing.csv':table(timing),
            'development.csv':table(ds),'regressions.csv':table(de),
            'summary.json':json.dumps(decision(stats),indent=2)+'\n'}


if __name__=='__main__':
    folder=Path(sys.argv[1]) if sys.argv[1:] else R
    result=build(folder)
    if '--write' in sys.argv:
        for k,t in result.items():
            (folder/k).write_bytes(t.encode())
    print(result['summary.json'],end='')
