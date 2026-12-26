"""Independent queue and document audit. No prediction sees the annotation manifest."""
from pathlib import Path
from collections import defaultdict
from statistics import median
from math import isfinite
import sys
from audit79 import check,rows,table
from stage79b.policy import refine
from stage80.policy import revise as earlier
from stage80b.plan import R as previous
from stage79.queue import schedule
from stage81.plan import R,jobs,VARIANTS
from stage81.policy import revise
from stage81.queue import protected

def check_signal(r):
    check(dict(r,new=r['first79']))
    if refine(r)!=r['prior80'] or earlier(r)!=r['prior81'] or revise(r)!=r['new']:
        raise ValueError('policy drift')
    if len(r['first_title'])!=len(r['z'])+1 or any(not isfinite(x) or x<0 for x in r['ms81']):
        raise ValueError('bad signal')
    known={e['title'] for e in r['list81']}
    titles=r['first_title'].copy()
    for k,item in r['retried'].items():
        j=int(k)-1
        if not 1<=j<len(titles) or titles[j] or r['prior81'][j-1]['split']:
            raise ValueError('unauthorized OCR')
        if item['title'] and item['title'] not in known:
            raise ValueError('unlisted retry')
        titles[j]=item['title']
    if titles!=r['title81']:
        raise ValueError('changed heading')
    for a,b in zip(r['prior81'],r['new'],strict=True):
        if a['split']!=b['split'] and (not b['review'] or b['reason']!='independent_list_item'):
            raise ValueError('unsafe change')
    r['bare']=revise(r,listed=False)

def ranks(q):
    return {(x['packet'],x['right']):x['rank'] for x in q}

def stress(t,dev):
    old=rows(previous/'output.jsonl')
    for v in VARIANTS:
        if v=='repeat':
            continue
        batch=[dict(r,prior81=r['new'],new=r['reranked']) for r in old if r['group']==v]
        before=ranks(schedule([dict(r,new=r['prior81']) for r in batch],7))
        failed=ranks(schedule(batch,7))
        frozen=protected(batch)
        stable=ranks(frozen['review_now']+frozen['waiting'])
        for k,p in before.items():
            if p<=7 and stable.get(k)!=p:
                raise ValueError('lost protected slot')
        r=dev[v]
        if batch[2]['prior81']!=r['prior81']:
            raise ValueError('development baseline drift')
        for j,(a,b,c) in enumerate(zip(r['prior81'],r['bare'],r['new'],strict=True),2):
            key=(3,j)
            t['regression'].append(dict(group=v,right=j,title=r['title81'][j-1],expected=1,
                 before=a['split'],marked=int(a['review']),without=b['split'],bare_marked=int(b['review']),
                 after=c['split'],review=int(c['review']),previous_rank=before.get(key,''),
                 unsafe_rank=failed.get(key,''),protected_rank=stable.get(key,''),flags='|'.join(c['flags'])))

def audit(v,items,t,methods=None):
    batch=[r for r,docs in items]
    base=protected(batch,'prior81')
    cap=base['capacity']
    pinned=ranks(base['review_now'])
    for key,name in methods or [('prior81','80'),('bare','81_no_notice'),('new','81')]:
        q=protected(batch,key)
        idx=ranks(q['review_now']+q['waiting'])
        if cap!=sum(len(r['z']) for r in batch)//5 or not all(idx.get(k)==p for k,p in pinned.items()):
            raise ValueError('protected review moved')
        if key=='new':
            t['queue'].extend(q['review_now']+q['waiting'])
        edges=[]
        exact=multi=allmulti=count=0
        for r,docs in items:
            i=r['packet']
            issuer=docs[0]['issuer']
            bounds=[0]
            for d in docs:
                bounds.append(bounds[-1]+d['pages'])
            if bounds[-1]!=len(r[key])+1:
                raise ValueError('wrong length')
            cuts=[0]+[j for j,e in enumerate(r[key],1) if e['split']]+[bounds[-1]]
            spans=set(zip(cuts,cuts[1:]))
            for d,l,h in zip(docs,bounds,bounds[1:]):
                ok=int((l,h) in spans)
                exact+=ok
                count+=1
                multi+=ok*(h-l>1)
                allmulti+=int(h-l>1)
                t['documents'].append(dict(group=v,packet=i,issuer=issuer,method=name,
                    title=d['title'],start=l+1,end=h,exact=ok))
            for j,(e,a) in enumerate(zip(r[key],r['prior81'],strict=True),2):
                truth=int(j-1 in bounds)
                err=int(e['split']!=truth)
                p=idx.get((i,j),0)
                title=(r['title81'] if key!='bare' else r['first_title'])[j-1]
                listing=[str(u['page']) for u in r['list81'] if u['title']==title] if key!='bare' else []
                x=dict(group=v,method=name,packet=i,issuer=issuer,right=j,y=truth,split=e['split'],
                       error=err,marked=int(e['review']),rank=p or '',inside=int(0<p<=cap),
                       outside=err*int(not 0<p<=cap),silent=err*int(not p),
                       fixed=int(not err and a['split']!=truth),lost=int(err and a['split']==truth),
                       heading=title,notice_pages='|'.join(listing),flags='|'.join(e['flags']))
                edges.append(x)
                if key=='new' and (err or x['fixed'] or a['review']!=e['review']):
                    t['cases'].append(x)
        t['boundaries'].extend(edges)
        metrics={k:sum(e[k] for e in edges) for k in ('error','outside','silent','marked','inside','fixed','lost')}
        t['comparison'].append(dict(group=v,method=name,edges=len(edges),budget=cap,**metrics,
                 exact=exact,docs=count,multi=multi,multi_n=allmulti))
    t['timing'].append(dict(group=v,packets=len(items),rereads=sum(len(r['retried']) for r in batch),
           base_p50_ms=median(r['ms81'][0] for r in batch),added_p50_ms=median(r['ms81'][1] for r in batch),
           base_total_ms=sum(r['ms81'][0] for r in batch),added_total_ms=sum(r['ms81'][1] for r in batch)))

def reports(data,dev):
    groups=defaultdict(list)
    t=defaultdict(list)
    for r,(v,i,s,g) in zip(data,jobs(),strict=True):
        if (v,i)!=(r['group'],r['packet']):
            raise ValueError('misaligned input')
        check_signal(r)
        if v=='repeat':
            a=groups['original'][i-1][0]
            if any(a[k]!=r[k] for k in ('prior81','new','list81','title81','retried','z')):
                raise ValueError('unstable results')
        groups[v].append((r,[s['docs'][k] for k in g]))
    for v,items in groups.items():
        audit(v,items,t)
    for r in dev:
        check_signal(r)
    stress(t,{r['group']:r for r in dev})
    for name in ('80','81_no_notice','81'):
        selected=[x for x in t['comparison'] if x['group']!='repeat' and x['method']==name]
        t['total'].append(dict(method=name,**{k:sum(x[k] for x in selected) for k in selected[0] if k not in ('group','method')}))
    return {k:table(v) for k,v in t.items()}

if __name__=='__main__':
    dest=Path(sys.argv[2])
    dest.mkdir(exist_ok=False)
    for k,v in reports(rows(Path(sys.argv[1])),rows(Path(sys.argv[3]) if len(sys.argv)>3 else R/'dev.jsonl')).items():
        (dest/(k+'.csv')).write_bytes(v.encode())
