"""Recreate paired results and matched review budgets using frozen scores only."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
from audit60 import measure,rows,table,times
from stage64.calibrate import metrics
from stage65.policy import propose,guard
from stage66.plan import R,accept,jobs
from stage66.policy import decide,rank
from stage66.review import queue


def label(r):
    return ('long_' if r['packet']>18 else '')+r['variant']


def matched(old,new,label=label):
    """Use the baseline review count only. No labels are used for ranking."""
    budgets=Counter()
    pools=defaultdict(list)
    for a,b in zip(old,new,strict=True):
        group=label(a)
        budgets[group]+=sum(e['review'] for e in a['outputs'])
        for i,e in enumerate(b['outputs']):
            pools[group].append((rank(e),b['packet'],i))
    return {g:{(i,k) for _,i,k in sorted(p,key=lambda x:x[0],reverse=True)[:budgets[g]]}
            for g,p in pools.items()}


def methods(a,b,params,pol,keep):
    if a['ocr']!=b['ocr'] or not all(all(h[k]==v for k,v in orig.items())
            for orig,h in zip(a['hints'],b['hints'],strict=True)):
        raise ValueError('different input')
    prev=guard(propose(a['logits'],params['sequence']['policy']),a['hints'])
    plain=propose(b['logits'],params['uniform']['policy'])
    guarded=guard(plain,a['hints'])
    new=decide(b,pol)
    if prev!=a['outputs'] or new!=b['outputs']:
        raise ValueError('decision drift')
    return dict(prior=prev,uniform=plain,guard65=guarded,
                no_review=[dict(split=e['split'],review=False) for e in new],
                matched=[dict(split=e['split'],review=(a['packet'],j) in keep)
                         for j,e in enumerate(new)],candidate=new)


def slices(docs):
    result=[]
    for group in ('original','reordered','jpeg'):
        data=[d for d in docs if d['group']==group]
        for subset in ['application_multi','other_multi','single',*sorted({d['issuer'] for d in data})]:
            a=[d for d in data if subset in (d['category'],d['issuer'])]
            result.append(dict(group=group,subset=subset,docs=len(a),
                               prior=sum(d['prior'] for d in a),candidate=sum(d['candidate'] for d in a),
                               recovered=sum(d['candidate']>d['prior'] for d in a),
                               lost=sum(d['candidate']<d['prior'] for d in a)))
    return table(result)


def aggregate(folder=R, *, R=R, jobs=jobs, label=label, methods=methods, queue=queue, accept=accept):
    params=json.loads((R.parent/'65/training.json').read_bytes())['variants']
    policy=json.loads((R/'policy.json').read_bytes())
    old,new=[rows(folder/(m+'.jsonl')) for m in ('prior','candidate')]
    keep=matched(old,new,label)
    counts=defaultdict(lambda:defaultdict(Counter))
    latency=defaultdict(lambda:defaultdict(list))
    peak=defaultdict(Counter)
    cal=defaultdict(list)
    docs,edges,timing=[],[],[]
    cache={}
    changes=defaultdict(Counter)
    for (v,i,s,g),a,b in zip(jobs(),old,new,strict=True):
        if any((x['variant'],x['packet'])!=(v,i) for x in (a,b)):
            raise ValueError('order mismatch')
        group=label(a)
        out=methods(a,b,params,policy,keep[group])
        if v=='original':
            cache[i]=out
        if v=='repeat' and out!=cache[i]:
            raise ValueError('unstable repeat')
        meta=dict(group=group,packet=i)
        truth=[dict(key=k,**s['docs'][k]) for k in g]
        failed={}
        for m,items in out.items():
            c,detail=measure(truth,items)
            counts[group][m].update(c)
            failed[m]=set(detail['failed'])
        start=1
        first=set()
        for d in truth:
            first.add(start)
            kind=('single' if d['pages']==1 else
                  'application_multi' if d['kind']=='application' else 'other_multi')
            docs.append(dict(**meta,key=d['key'],issuer=d['issuer'],title=d['title'],
                category=kind,first=start,last=start+d['pages']-1,
                **{m:int(d['key'] not in keys) for m,keys in failed.items()}))
            start+=d['pages']
        for j,e in enumerate(out['candidate'],2):
            y=int(j in first)
            prior=out['prior'][j-2]
            plain=out['uniform'][j-2]
            edges.append(dict(**meta,right=j,truth=y,prior=prior['split'],uniform=plain['split'],
                guard65=out['guard65'][j-2]['split'],candidate=e['split'],
                old_review=int(prior['review']),matched_review=int(out['matched'][j-2]['review']),
                review=int(e['review']),reason=e['reason'],flags='|'.join(e['flags']),
                p_start=e['p'],risk=e['risk'],decision=e['decision']))
            if 'strict' in out:
                edges[-1].update(a_split=out['phase_a'][j-2]['split'],a_review=int(out['phase_a'][j-2]['review']),
                                 strict_review=int(out['strict'][j-2]['review']))
            for name,p in [('prior',prior['p']),('uniform_raw',plain['raw']),
                           ('uniform',plain['p']),('candidate',e['p'])]:
                cal[group,name].append((p,y))
            def state(x):
                return ('correct' if x['split']==y else 'wrong')+('_held' if x['review'] else '_pass')
            changes[group][state(prior)+'_to_'+state(e)]+=1
        ms={}
        for mode,r in [('prior',a),('candidate',b)]:
            if r['total_ms']<r['read_ms']+r['model_ms']:
                raise ValueError('timing mismatch')
            for k in ('read_ms','model_ms','total_ms'):
                ms[mode+'_'+k]=r[k]
            for k,n in r['peak'].items():
                peak[mode][k]=max(peak[mode][k],n)
        timing.append(dict(**meta,ocr=b['ocr'],**ms))
        for kind in [group]+(['paired'] if group in ('original','repeat') else []):
            for k,n in ms.items():
                latency[kind][k].append(n)
    comp=[]
    for group,by_method in counts.items():
        if by_method['prior']['review']!=by_method['matched']['review']:
            raise ValueError('budget drift')
        for m,c in by_method.items():
            errors=c['silent']+c['silent_fp']
            passed=c['edges']-c['review']
            comp.append(dict(group=group,method=m,**{k:c[k] for k in (
                'docs','exact_docs','multi_doc','multi_hit','multi','multi_exact','multi_uncut',
                'edges','fn','fp','review','silent','silent_fp','exact_packet','packets')},
                correct_passed=passed-errors,wrong_passed=errors,
                risk=round(errors/passed,6) if passed else None))
    calibration=[dict(group=g,method=m,n=len(x),**metrics(x)) for (g,m),x in cal.items()]
    cost={k:{m:times(a) for m,a in v.items()} for k,v in latency.items()}
    gate={v:accept(counts[v]['prior'],counts[v]['candidate']) for v in ('original','jpeg')}
    gate['long']=all(counts[g]['candidate']['fp']==0 for g in ('long_original','long_jpeg'))
    gate['calibration']=all(metrics(cal[g,'candidate'])[k]<metrics(cal[g,'uniform'])[k]
                         for g in ('original','jpeg') for k in ('brier','ece'))
    paired=cost['paired']
    budget=dict(time=paired['candidate_total_ms']['median']<=1.1*paired['prior_total_ms']['median'],
                rss=peak['candidate']['self_kib']<=1.1*peak['prior']['self_kib'])
    result=dict(counts=counts,changes=changes,latency=cost,peak=peak,gate=gate,budget=budget,
                eligible=all(gate.values()) and all(budget.values()),automatic_registration=False)
    return {'summary.json':json.dumps(result,indent=2)+'\n','comparison.csv':table(comp),
            'slices.csv':slices(docs),'documents.csv':table(docs),'boundaries.csv':table(edges),
            'calibration.csv':table(calibration),'timing.csv':table(timing),
            'review.csv':table(list(queue(new)))}


if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else R
    results=aggregate(folder)
    if '--write' in sys.argv:
        for name,data in results.items():
            (folder/name).write_bytes(data.encode())
    print(results['summary.json'],end='')
