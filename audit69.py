"""Rebuild the paired audit, including fixed-capacity counterfactuals, offline."""
import json, random, sys
from collections import Counter,defaultdict
from pathlib import Path
from statistics import median
from audit60 import measure,rows,table
from audit68 import proposals
from stage68b.plan import jobs as development
from stage69.plan import R,jobs
from stage69.policy import decide,rank

METHODS=('raw','prior','candidate','no_geometry','layout')
QUEUES=('prior','candidate','no_geometry','rerank','layout')
MODEL=json.loads((R/'model.json').read_bytes())

def verified(r):
    old=proposals(r,True)
    layout=decide(r,MODEL)
    if len(layout)!=len(r['z']) or layout!=r['layout']:
        raise ValueError('layout policy drift')
    for e,o in zip(layout,old['candidate'],strict=True):
        if (o['review'] or e['split']!=o['split']) and not e['review']:
            raise ValueError('lost warning')
        if e['decision']!=(None if e['review'] else e['split']):
            raise ValueError('review bypass')
    return dict(old,layout=layout,no_geometry=decide(r,MODEL,visual=False))

def rank_set(edges,method,size):
    if not 0<=size<=len(edges):
        raise ValueError('budget')
    m='layout' if method=='rerank' else method
    return set(sorted(range(len(edges)),key=lambda i:rank(edges[i][m],edges[i]['z'],m),
                      reverse=True)[:size])

def collect(stream,expected,dev=False):
    groups=defaultdict(list)
    for r,(v,i,s,g) in zip(stream,expected,strict=True):
        if (v,i)!=(r['group'],r['packet']):
            raise ValueError('packet mismatch')
        if dev:
            r['layout']=decide(r,MODEL)
        pred=verified(r)
        docs=[dict(s['docs'][k],key=k) for k in g]
        truth=sum(([1]+[0]*(d['pages']-1) for d in docs),[])[1:]
        if len(r['z'])!=len(truth):
            raise ValueError('edge count')
        meta=dict(group=v,packet=i,issuer=docs[0]['issuer'])
        edges=[dict(**meta,right=j+2,y=y,z=r['z'][j],**{m:pred[m][j] for m in METHODS})
               for j,y in enumerate(truth)]
        groups[v].append((meta,edges,docs))
    return groups

def stats(v,packets):
    edges=[e for _,seq,_ in packets for e in seq]
    n=len(edges)
    quota=sum(e['prior']['review'] for e in edges)
    budgets=dict(equal=quota,**{str(k):n*k//100 for k in [15,20,30]})
    counts,capacity,detail,documents,checks=[],[],[],[],[]
    counters=defaultdict(Counter)
    selected={}
    for label,size in budgets.items():
        for method in QUEUES:
            take=rank_set(edges,method,size)
            name='candidate' if method=='rerank' else method
            miss=[e for i,e in enumerate(edges) if i not in take and e[name]['split']!=e['y']]
            fn=sum(e['y'] for e in miss)
            capacity.append(dict(group=v,budget=label,method=method,review=size,edges=n,
                                 unmarked=len(miss),fn=fn,fp=len(miss)-fn))
            if label=='equal':
                selected[method]=take
                for e in miss:
                    counters[e['issuer']][method+'_silent']+=1
    for eidx,e in enumerate(edges):
        item={k:e[k] for k in ('group','packet','issuer','right','y')}
        for m in METHODS:
            item[m]=e[m]['split']
            item[m+'_flag']=int(e[m]['review'])
            if m in selected:
                item[m+'_equal']=int(eidx in selected[m])
        item['rerank_equal']=int(eidx in selected['rerank'])
        l=e['layout']
        detail.append(dict(**item,probability=round(l['p'],6),reason=l['reason'],
                           flags='|'.join(l['flags']),decision=l['decision']))
        if l['review']:
            checks.append(dict(group=v,packet=e['packet'],left=e['right']-1,right=e['right'],
                               proposal=l['split'],decision=None,flags='|'.join(l['flags']),
                               priority=round(l['priority'],6)))
    hits={}
    for method in METHODS:
        total=Counter()
        for meta,seq,docs in packets:
            c,d=measure(docs,[e[method] for e in seq])
            total.update(c)
            by=counters[meta['issuer']]
            by[method]+=c['exact_docs']
            by['docs']+=len(docs) if method=='raw' else 0
            for doc in docs:
                hits[method,doc['key']]=int(doc['key'] not in d['failed'])
        lost=sum(e['raw']['split']==e['y']!=e[method]['split'] for e in edges)
        fixed=sum(e['raw']['split']!=e['y']==e[method]['split'] for e in edges)
        counts.append(dict(group=v,method=method,unmarked=total['silent']+total['silent_fp'],
                           lost=lost,fixed=fixed,**{k:total[k] for k in
                           'review edges silent silent_fp fn fp exact_docs docs multi_exact multi multi_hit multi_doc exact_packet packets'.split()}))
    for meta,_,docs in packets:
        for d in docs:
            documents.append(dict(**meta,key=d['key'],title=d['title'],pages=d['pages'],
                                  **{m:hits[m,d['key']] for m in METHODS}))
    return counts,capacity,detail,documents,checks,counters

def intervals(group,counters):
    rng=random.Random(690)
    data=list(counters.values())
    if len(data)<2:
        raise ValueError('insufficient issuer count')
    acc=[]; err=[]
    for _ in range(5000):
        batch=rng.choices(data,k=len(data))
        acc.append(100*sum(x['layout']-x['candidate'] for x in batch)/sum(x['docs'] for x in batch))
        err.append(sum(x['layout_silent']-x['candidate_silent'] for x in batch))
    def ci(y):
        y.sort()
        return [round(y[i],4) for i in (124,4874)]
    return dict(group=group,issuers=len(data),doc_pp_lo=ci(acc)[0],doc_pp_hi=ci(acc)[1],
                equal_error_lo=ci(err)[0],equal_error_hi=ci(err)[1])

def build(path=R/'output.jsonl'):
    stream=rows(path)
    groups=collect(stream,jobs())
    for one,two in zip(groups['original'],groups['repeat'],strict=True):
        if one[2]!=two[2] or [dict(e,group='') for e in one[1]]!=[dict(e,group='') for e in two[1]]:
            raise ValueError('repeat divergence')
    tables=defaultdict(list)
    for v,packets in groups.items():
        result=stats(v,packets)
        for k,tab in zip(('comparison','budgets','boundaries','documents','review'),result[:-1],strict=True):
            tables[k].extend(tab)
        tables['paired'].append(intervals(v,result[-1]))
        sample=[r for r in stream if r['group']==v]
        for tag in ('before','added','combined'):
            ms=[r['added_ms']+r['before_ms'] if tag=='combined' else r[tag+'_ms'] for r in sample]
            if any(not 0<t<1e6 for t in ms):
                raise ValueError('invalid time')
            tables['timing'].append(dict(group=v,part=tag,n=len(ms),p50_ms=round(median(ms),3),
                                         p95_ms=round(sorted(ms)[int(.95*len(ms)-1e-9)],3)))
    old=rows(R.parent/'68b/output.jsonl')
    variants=('original','jpeg','reordered')
    features={(r['group'],r['packet']):r['features'] for r in rows(R/'dev.jsonl')}
    dev=collect([dict(r,features=features[r['group'],r['packet']]) for r in old if r['group'] in variants],
                (j for j in development() if j[0] in variants),True)
    for v,packets in dev.items():
        c,b,d,*_=stats(v,packets)
        tables['development'].extend(c)
        tables['dev_budgets'].extend(b)
        tables['regression'].extend(e for e in d if e['candidate']!=e['y'] or e['layout']!=e['y'])
    a,b=[next(r for r in tables['comparison'] if r['group']=='original' and r['method']==m)
         for m in ('candidate','layout')]
    u,w=[next(r['unmarked'] for r in tables['budgets'] if r['group']=='original'
              and r['method']==m and r['budget']=='equal') for m in ('candidate','layout')]
    summary=dict(repeat=True,doc_change=b['exact_docs']-a['exact_docs'],equal_error_change=w-u,
                 unmarked_change=b['unmarked']-a['unmarked'],lost_change=b['lost']-a['lost'],
                 replace=b['exact_docs']>a['exact_docs'] and w<u and b['unmarked']<=a['unmarked']
                         and b['lost']<=a['lost'],automatic_registration=False)
    files={k+'.csv':table(v) for k,v in tables.items()}
    files['summary.json']=json.dumps(summary,indent=2)+'\n'
    return files

if __name__=='__main__':
    out=build(Path(sys.argv[1]) if len(sys.argv)>1 else R/'output.jsonl')
    if len(sys.argv)>2:
        dest=Path(sys.argv[2])
        dest.mkdir(exist_ok=True)
        for name,content in out.items():
            with (dest/name).open('x',encoding='utf8',newline='') as f:
                f.write(content)
    print(out['summary.json'])
