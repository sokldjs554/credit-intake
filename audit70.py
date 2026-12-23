"""Offline paired re-scoring. Review budgets never affect real decisions."""
from collections import Counter,defaultdict
from math import ceil,isfinite
from pathlib import Path
from statistics import median
import json,random,sys
from audit69 import rows,table,measure,verified,jobs as dev_jobs
from stage70.plan import R,jobs
from stage70.policy import decide

METHODS=('raw','candidate','layout','plain','no_veto','guard')
QUEUES={'layout':('layout','layout'),'rerank':('layout','guard'),
        'resplit':('guard','layout'),'guard':('guard','guard'),
        'plain':('plain','plain'),'no_veto':('no_veto','no_veto')}
KEYS='exact_docs docs multi_exact multi multi_hit multi_doc exact_packet packets edges fn fp review silent silent_fp lost fixed lost_unmarked'.split()

def checks(r):
    old=verified(r)
    guard=decide(r)
    if r['guard']!=guard:
        raise ValueError('guard mismatch')
    for e,b,z in zip(guard,r['layout'],r['z'],strict=True):
        if (b['review'] or e['split']!=b['split'] or e['split']!=int(z>=0)) and not e['review']:
            raise ValueError('unmarked change')
        if e['decision']!=(None if e['review'] else e['split']):
            raise ValueError('unexpected release')
    return dict(old,guard=guard,plain=decide(r,auxiliary=False),no_veto=decide(r,protect=False))

def collect(stream,expected):
    groups=defaultdict(list)
    for r,(v,i,s,g) in zip(stream,expected,strict=True):
        if (v,i)!=(r['group'],r['packet']):
            raise ValueError('wrong packet')
        pred=checks(r)
        docs=[dict(s['docs'][k],key=k) for k in g]
        truth=sum(([1]+[0]*(d['pages']-1) for d in docs),[])[1:]
        if len(r['z'])!=len(truth):
            raise ValueError('wrong page count')
        meta=dict(group=v,packet=i,issuer=docs[0]['issuer'])
        edges=[dict(**meta,right=j+2,y=y,z=r['z'][j],**{m:pred[m][j] for m in METHODS},
                    p=r['scores'][j][0],inside=r['scores'][j][1],prior=r['previous'][j])
               for j,y in enumerate(truth)]
        groups[v].append((meta,edges,docs))
    return groups

def rank_set(edges,m,size):
    if not 0<=size<=len(edges):
        raise ValueError('budget')
    def key(i):
        e=edges[i][m]
        return (e['review'],e['priority'],-abs(edges[i]['z']))
    return set(sorted(range(len(edges)),key=key,reverse=True)[:size])

def analyze(packets):
    v=packets[0][0]['group']
    counts,capacity,boundaries,documents,review=[],[],[],[],[]
    per=defaultdict(Counter)
    edges=[e for _,seq,_ in packets for e in seq]
    n=len(edges)
    quota={m:sum(e[m]['review'] for e in edges) for m in ['layout','prior']}
    quota.update(p20=n//5,p30=3*n//10)
    equal={}
    for label,size in quota.items():
        for name,(pred,order) in QUEUES.items():
            selected=rank_set(edges,order,size)
            missed=[e for j,e in enumerate(edges) if j not in selected and e[pred]['split']!=e['y']]
            fn=sum(e['y'] for e in missed)
            capacity.append(dict(group=v,budget=label,method=name,review=size,edges=n,
                                 unmarked=len(missed),fn=fn,fp=len(missed)-fn))
            if label=='layout':
                equal[name]=selected
                for e in missed:
                    per[e['issuer']][name+'_miss']+=1
    for j,e in enumerate(edges):
        m={k:e[k] for k in ('group','packet','issuer','right')}
        a,b=e['layout'],e['guard']
        boundaries.append(dict(**m,y=e['y'],raw=e['raw']['split'],layout=a['split'],layout_flag=int(a['review']),
                               guard=b['split'],guard_flag=int(b['review']),layout_equal=int(j in equal['layout']),
                               guard_equal=int(j in equal['guard']),plain=e['plain']['split'],no_veto=e['no_veto']['split'],
                               start_score=round(e['p'],6),inside_score=round(e['inside'],6),
                               reason=b['reason'],flags='|'.join(b['flags']),decision=b['decision']))
        if b['review']:
            review.append(dict(**m,proposal=b['split'],reason=b['reason'],flags='|'.join(b['flags']),
                               priority=b['priority'],decision=None))
    hits={}
    for method in METHODS:
        total=Counter()
        for meta,seq,docs in packets:
            c,d=measure(docs,[e[method] for e in seq])
            total.update(c)
            item=per[meta['issuer']]
            item[method]+=c['exact_docs']
            if method=='raw':
                item['docs']+=c['docs']
            for doc in docs:
                hits[method,doc['key']]=int(doc['key'] not in d['failed'])
        for e in edges:
            if e['raw']['split']==e['y']!=e[method]['split']:
                total['lost']+=1
                total['lost_unmarked']+=int(not e[method]['review'])
            if e['raw']['split']!=e['y']==e[method]['split']:
                total['fixed']+=1
        counts.append(dict(group=v,method=method,unmarked=total['silent']+total['silent_fp'],
                           **{k:total[k] for k in KEYS}))
    for meta,_,docs in packets:
        for d in docs:
            documents.append(dict(**meta,key=d['key'],title=d['title'],pages=d['pages'],
                                  **{m:hits[m,d['key']] for m in METHODS}))
    return counts,capacity,boundaries,documents,review,per

def paired(group,per):
    a=list(per.values())
    rng=random.Random(700)
    doc,errors=[],[]
    for _ in range(5000):
        batch=rng.choices(a,k=len(a))
        doc.append(100*sum(x['guard']-x['layout'] for x in batch)/sum(x['docs'] for x in batch))
        errors.append(sum(x['guard_miss']-x['layout_miss'] for x in batch))
    doc.sort();errors.sort()
    return dict(group=group,issuers=len(a),doc_pp_lo=round(doc[124],4),doc_pp_hi=round(doc[4874],4),
                errors_lo=errors[124],errors_hi=errors[4874])

def development():
    stream=[]
    for old,extra in zip(rows(R.parent/'69/output.jsonl'),rows(R/'dev.jsonl'),strict=True):
        if (old['group'],old['packet'])!=(extra['group'],extra['packet']):
            raise ValueError('dev mismatch')
        old.update(extra)
        old['guard']=decide(old)
        stream.append(old)
    return collect(stream,dev_jobs())

def build(path=R/'output.jsonl'):
    stream=rows(path)
    groups=collect(stream,jobs())
    def stable(r):
        return {k:v for k,v in r.items() if k!='group' and not k.endswith('_ms')}
    if [stable(r) for r in stream if r['group']=='original']!=[stable(r) for r in stream if r['group']=='repeat']:
        raise ValueError('different repeat')
    tables=defaultdict(list)
    eligible=True
    for v,packets in groups.items():
        stats=analyze(packets)
        for name,t in zip(['comparison','budgets','boundaries','documents','review'],stats[:-1],strict=True):
            tables[name].extend(t)
        tables['paired'].append(paired(v,stats[-1]))
        tables['loans'].extend(analyze([p for p in packets if p[0]['packet']<=3])[0])
        a,b=[next(c for c in stats[0] if c['method']==m) for m in ('layout','guard')]
        old,new=[next(c['unmarked'] for c in stats[1] if c['method']==m and c['budget']=='layout')
                 for m in ('layout','guard')]
        ok=(b['exact_docs']>a['exact_docs'] if v in ('original','repeat') else
            b['exact_docs']>=a['exact_docs'] if v!='reordered' else True)
        eligible &= ok and new<=old and b['lost']<=a['lost']
        sample=[r for r in stream if r['group']==v]
        for tag in ('shared','additional','combined'):
            ts=sorted(r['shared_ms']+r['additional_ms'] if tag=='combined' else r[tag+'_ms'] for r in sample)
            if any(not isfinite(t) or t<=0 for t in ts):
                raise ValueError('timing')
            tables['timing'].append(dict(group=v,step=tag,n=len(ts),p50_ms=round(median(ts),4),
                                         p95_ms=round(ts[ceil(.95*len(ts))-1],4)))
    for v,packets in development().items():
        c,b,e,*_=analyze(packets)
        tables['development'].extend(c)
        tables['dev_budgets'].extend(b)
        tables['regression'].extend(a for a in e if a['layout']!=a['y'] or a['guard']!=a['y'])
    cases={(a['group'],a['packet'],a['right']):a for a in tables['regression']}
    old_flips=[cases['original',6,i] for i in (2,13)]
    old_pass=[cases['jpeg',12,9],cases['skew',7,7]]
    regression=all(a['raw']==a['y']==a['guard']!=a['layout'] for a in old_flips) and all(
        a['layout']!=a['y'] and not a['layout_flag'] and a['guard_flag'] for a in old_pass)
    summary=dict(repeat=True,regression=regression,eligible=bool(eligible and regression),automatic_registration=False)
    files={k+'.csv':table(v) for k,v in tables.items()}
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
