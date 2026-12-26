"""Paired audit. Standard library only. Verify policies before scoring."""
from collections import defaultdict
from pathlib import Path
import sys,csv,io,json,math
from stage81.queue import protected
from stage83.reset import revise
from stage85.policy import process,inbox
from .plan import R,jobs

def spans(bits):
    edges=[1]+[j for j,a in enumerate(bits,2) if a]+[len(bits)+2]
    return list(zip(edges,edges[1:]))

def table(rows):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=rows[0],lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return buf.getvalue()

def queues(items):
    return {(a['packet'],a['right']):a for k in ['review_now','waiting'] for a in items[k]}

def metrics(a,d):
    n=len(a)
    def count(k):return sum(b[k] for b in a)
    return dict(n=n,wrong=count('wrong'),miss=count('miss'),over=count('over'),
      outside=count('outside'),silent=count('silent'),alerts=count('alert'),now=count('now'),
      waiting=count('alert')-count('now'),fixed=count('fixed'),lost=count('lost'),
      exact=sum(e['exact'] for e in d),docs=len(d),multi_exact=sum(e['exact']for e in d if e['pages']>1),
      multi=sum(e['pages']>1 for e in d))

def audit(path,plan=jobs,supplement=None,extended=False,safe=False):
    from stage86b.policy import recover
    names=['82b','85']+(['86b'] if extended else [])
    sectors=['finance','municipal'] if plan==jobs else ['bank_and_support','startup']
    if safe:
        from stage86c.policy import decide,queue
        from stage86c.plan import jobs as newest
        names.append('86c')
        if plan==newest:sectors=['guarantee']
    def read(f):
        if supplement is None:yield from map(json.loads,f)
        else:
            with supplement.open() as extra:
                for a,b in zip(map(json.loads,f),map(json.loads,extra),strict=True):
                    if {k:a[k] for k in ['packet','group']}!={k:b[k] for k in ['packet','group']}:raise ValueError('wrong replay')
                    yield dict(a,**b)
    groups=defaultdict(list)
    original={}
    with path.open() as f:
        for (v,i,s,g),r in zip(plan(),read(f),strict=True):
            if (r['group'],r['packet'])!=(v,i):raise ValueError('out of order')
            if process(r,r['p84'],r['signs'])!=r['trial']:raise ValueError('policy mismatch')
            if extended and r['final']!=recover(r,r['observations']):raise ValueError('crop mismatch')
            if safe and r['safe']!=decide(r,r['checks']):raise ValueError('protected policy mismatch')
            if v=='repeat':
                if safe and r['safe']!=original[i]['safe']:raise ValueError('safe repeat mismatch')
                if extended and r['final']!=original[i]['final']:raise ValueError('repeat mismatch')
                if any(original[i][k]!=r[k] for k in ('p84','trial','new','signs')):raise ValueError('repeat mismatch')
                continue
            if v=='original':original[i]=r
            groups[v].append((r,[s['docs'][k] for k in g]))
    pairs=[];docs=[];timing=[];totals=[]
    for v,items in groups.items():
        batch=[r for r,_ in items]
        prior=queues(protected(batch))
        after=queues(inbox(batch))
        if safe:kept=queues(queue(batch))
        for r,g in items:
            i=r['packet']
            meta=dict(group=v,packet=i,issuer=g[0]['issuer'],sector=sectors[int(i>(3 if plan==jobs else 2))])
            gold=sum(([1]+[0]*(d['pages']-1) for d in g),[])[1:]
            b,t=r['total85_ms']
            timing.append(dict(**meta,baseline_ms=b,added_ms=t,total_ms=b+t))
            methods=[('82b',r['new'],prior),('85',r['trial'],after)]
            if extended:
                timing[-1].update(crops=len(r['observations']),extra_ms86=r['extra_ms86'])
                methods.append(('86b',r['final'],after))
            if safe:
                timing[-1].update(second=len(r['checks']),extra_ms86c=r['extra_ms86c'],
                    full_ms=b+t+r['extra_ms86']+r['extra_ms86c'])
                methods.append(('86c',r['safe'],kept))
            for name,arr,q in methods:
                for j,(e,a,y,p) in enumerate(zip(arr,r['new'],gold,r['p84'],strict=True),2):
                    chosen=q.get((i,j),{})
                    now=chosen.get('status')=='review_now'
                    if bool(chosen)!=e['review']:raise ValueError('queue mismatch')
                    miss=int(e['split']!=y)
                    pairs.append(dict(**meta,method=name,right=j,y=y,split=e['split'],wrong=miss,miss=miss*y,
                        over=miss*(1-y),outside=int(miss and not now),silent=int(miss and not e['review']),
                        alert=int(e['review']),now=int(now),fixed=int(a['split']!=y and not miss),
                        lost=int(a['split']==y and miss),rank=chosen.get('rank',''),reason=e['reason'],
                        p84=p,flags='|'.join(e['flags'])))
                pred=set(spans([e['split'] for e in arr]))
                for d,z in zip(g,spans(gold),strict=True):
                    docs.append(dict(**meta,method=name,title=d['title'],first=z[0],pages=d['pages'],exact=int(z in pred)))
    for key,values in [('all',['all']),('group',list(groups)),('sector',sectors),('issuer',s['issuers'])]:
        for val in values:
            for m in names:
                def filt(rows):return [a for a in rows if a['method']==m and a.get(key,'all')==val]
                totals.append(dict(by=key,value=val,method=m,**metrics(filt(pairs),filt(docs))))
    return dict(total=totals,boundaries=pairs,documents=docs,timing=timing)
if __name__=='__main__':
    src=Path(sys.argv[1]) if sys.argv[1:] else R/'output.jsonl'
    dest=Path(sys.argv[2]) if sys.argv[2:] else R
    dest.mkdir(parents=True,exist_ok=True)
    for k,a in audit(src).items():
        (dest/(k+'.csv')).write_bytes(table(a).encode('utf-8-sig'))
