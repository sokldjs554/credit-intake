"""Offline audit. Rebuild scores without importing PyTorch or requesting any PDF."""
import json,sys,csv,random
from pathlib import Path
from collections import Counter,defaultdict
from audit60 import rows,measure,table,times
from stage64.calibrate import metrics
from stage67.plan import R,jobs
from stage67.policy import decide,uncertain,reread,hint


def extra(row,items):
    out=[]
    for e,h,k in zip(items,row['h'],row['k'],strict=True):
        direction=2*e['split']-1
        if hint(h)!=direction or hint(k)!=direction:
            e=dict(e,flags=e['flags']+['missing_anchor'],review=True,decision=None)
        out.append(e)
    return out


def raw(logits):
    return [dict(split=int(z>=0),review=False) for z in logits]


def bootstrap(data):
    res=[]
    for group in ['original','reordered','jpeg','low','skew']:
        for label in ['all','application','without_combined']:
            pairs=defaultdict(list)
            for d in data:
                if d['group']!=group or (label=='application' and not d['multi_app']):
                    continue
                if label=='without_combined' and (not d['multi_app'] or '·' in d['title']):
                    continue
                pairs[d['issuer']].append(d['candidate']-d['prior'])
            blocks=[(sum(o),len(o)) for o in pairs.values()]
            def delta(b):
                return round(100*sum(x for x,_ in b)/sum(y for _,y in b),3)
            rng=random.Random(670)
            samples=sorted(delta(rng.choices(blocks,k=len(blocks))) for _ in range(5000))
            res.append(dict(group=group,subset=label,issuers=len(blocks),gain_pp=delta(blocks),
                            lo=samples[124],hi=samples[4874],better=sum(x>0 for x,_ in blocks),
                            worse=sum(x<0 for x,_ in blocks)))
    return table(res)


def aggregate(folder=R):
    policy=json.loads((R/'policy.json').read_bytes())
    old,new,controls=[rows(folder/(m+'.jsonl')) for m in ['prior','new','controls']]
    controls=iter(controls)
    # Exploratory equal coverage. Rank on stored policy flags and risk only.
    pools=defaultdict(list)
    budgets=Counter()
    for a,b in zip(old,new,strict=True):
        if b['packet']==31:
            continue
        v=b['group']
        budgets[v]+=sum(e['review'] for e in a['outputs'])
        pools[v].extend(((e['review'],e['risk']),b['packet'],j) for j,e in enumerate(b['outputs']))
    top={v:{(i,j) for _,i,j in sorted(p,key=lambda a:a[0],reverse=True)[:budgets[v]]}
         for v,p in pools.items()}
    counts=defaultdict(lambda:defaultdict(Counter))
    cal=defaultdict(list)
    cost=defaultdict(list)
    extra_ms=defaultdict(list)
    peak=Counter()
    stats=defaultdict(Counter)
    outputs={}
    documents=[];edges=[];timing=[];by_model=[]
    diff=defaultdict(Counter)
    for (v,i,s,g),a,b in zip(jobs(),old,new,strict=True):
        if any((r['group'],r['packet'])!=(v,i) for r in [a,b]) or a['ocr']!=b['ocr']:
            raise ValueError('unpaired inputs')
        group=('long_' if len(g)==1 else '')+v
        meta=dict(group=group,packet=i)
        truth=[dict(key=k,**s['docs'][k]) for k in g]
        issuer=truth[0]['issuer']
        y=[int(p==0) for d in truth for p in range(d['pages'])][1:]
        pred=decide(b,policy)
        if pred!=b['outputs']:
            raise ValueError('policy replay mismatch')
        mask=[uncertain(z,h) for z,h in zip(b['z'],b['h'],strict=True)]
        expected=[j for j,(z,h) in enumerate(zip(b['z'],b['h']),2) if b['ocr'] and reread(z,h)]
        if mask!=b['mask'] or expected!=b['retry_pages']:
            raise ValueError('routing drift')
        result=dict(prior=a['outputs'],candidate=pred,no_retry=decide(dict(b,k=b['h']),policy),
                    single=decide(dict(b,w=b['z']),policy),strict=extra(b,pred),focus=raw(b['z']))
        if len(g)>1:
            result['matched']=[dict(split=e['split'],review=(i,j) in top[v]) for j,e in enumerate(pred)]
        if v=='original':
            outputs[i]=result.copy()
        if v=='repeat' and result!=outputs[i]:
            raise ValueError('unstable repeat')
        if v in ('original','reordered'):
            ctrl=next(controls)
            if (ctrl['group'],ctrl['packet'])!=(v,i) or ctrl['mask']!=mask or ctrl['values']['focus']!=b['z']:
                raise ValueError('control drift')
            z=ctrl['values']
            if b['w']!=[w if flag else x for w,x,flag in zip(z['order'],z['focus'],mask,strict=True)]:
                raise ValueError('unexpected second pass')
            result.update({name:raw(x) for name,x in z.items()})
            result['always']=decide(dict(b,w=z['order']),policy)
            for name in ('fp32','int8'):
                diff[group,name]['flips']+=sum((x>=0)!=(v0>=0) for x,v0 in zip(z[name],b['z']))
                diff[group,name]['max_error']=max(diff[group,name]['max_error'],
                    max(abs(x-v0) for x,v0 in zip(z[name],b['z'])))
            for name,x in ctrl['ms'].items():
                if len(x)!=10:
                    raise ValueError('incomplete timings')
                extra_ms[group,name].extend(x)
        errors={}
        for name,items in result.items():
            c,d=measure(truth,items)
            counts[group][name].update(c)
            errors[name]=set(d['failed'])
        for d in truth:
            documents.append(dict(**meta,issuer=issuer,key=d['key'],title=d['title'],pages=d['pages'],
                multi_app=int(d['kind']=='application' and d['pages']>1),
                **{m:int(d['key'] not in errors[m]) for m in ['prior','candidate','focus','no_retry','single']}))
        stats[group].update(calls=int(any(mask)),n=1,fused=sum(mask),retries=len(expected),edges=len(y),
                            changed=sum(h!=k for h,k in zip(b['h'],b['k'])))
        for j,(target,p,q) in enumerate(zip(y,a['outputs'],pred,strict=True),2):
            if any((e['decision'] is None)!=e['review'] for e in (p,q)):
                raise ValueError('unsafe review')
            edges.append(dict(**meta,issuer=issuer,right=j,truth=target,prior=p['split'],candidate=q['split'],
                prior_review=int(p['review']),review=int(q['review']),decision=q['decision'],
                flags='|'.join(q['flags']),reason=q['reason'],p=q['p'],second=int(mask[j-2]),
                retry=int(j in expected),no_retry=result['no_retry'][j-2]['split'],
                strict=int(result['strict'][j-2]['review'])))
            for name,r in [('prior',p),('candidate',q)]:
                cal[group,name].append((r['p'],target))
        for name,r in [('prior',a),('candidate',b)]:
            if r['total_ms']<r['model_ms']+r['read_ms']:
                raise ValueError('bad timing')
            peak[name]=max(peak[name],r['peak']['self_kib'])
            for metric in ['total_ms','model_ms','read_ms']:
                cost[group,name,metric].append(r[metric])
                if group in ('original','repeat'):
                    cost['paired',name,metric].append(r[metric])
            timing.append(dict(**meta,method=name,total=r['total_ms'],model=r['model_ms'],
                               read=r['read_ms'],retry=r.get('retry_ms',0),ocr=r['ocr']))
    if next(controls,None):
        raise ValueError('extra controls')
    summary=[]
    for group,methods in counts.items():
        for name,c in methods.items():
            wrong=c['silent']+c['silent_fp']
            passed=c['edges']-c['review']
            summary.append(dict(group=group,method=name,unmarked=wrong,passed=passed,
                risk=round(wrong/passed,6) if passed else None,**{k:c[k] for k in (
                    'exact_docs','docs','multi_exact','multi','multi_hit','multi_doc','fn','fp',
                    'review','edges','exact_packet','packets','silent','silent_fp')}))
    for group,c in counts.items():
        if 'matched' in c and c['matched']['review']!=c['prior']['review']:
            raise ValueError('review count mismatch')
    for (group,name),x in extra_ms.items():
        by_model.append(dict(group=group,model=name,**times(x),flips=diff[group,name].get('flips'),
                             max_error=diff[group,name].get('max_error')))
    latency=[dict(group=g,method=m,metric=k,**times(x)) for (g,m,k),x in cost.items()]
    gate={}
    for v in ['original','jpeg','reordered']:
        oldc,c=counts[v]['prior'],counts[v]['candidate']
        gate[v]=(c['exact_docs']>=oldc['exact_docs'] and c['multi_exact']>=oldc['multi_exact']
                 and c['silent']+c['silent_fp']==0 and c['review']<=.3*c['edges'])
    gate['long']=all(counts[v]['candidate']['fp']==0 for v in ['long_original','long_jpeg'])
    gate['cpu']=times(cost['paired','candidate','total_ms'])['median']<=1.1*times(cost['paired','prior','total_ms'])['median']
    gate['memory']=peak['candidate']<=1.1*peak['prior']
    report=dict(gate=gate,eligible=all(gate.values()),peak_kib=peak,automatic_registration=False,
                routes=stats,calibration=[dict(group=g,method=m,**metrics(x)) for (g,m),x in cal.items()])
    return {'comparison.csv':table(summary),'boundaries.csv':table(edges),'documents.csv':table(documents),
            'timing.csv':table(timing),'models.csv':table(by_model),'latency.csv':table(latency),
            'paired.csv':bootstrap(documents),'summary.json':json.dumps(report,indent=2)+'\n'}


if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else R
    result=aggregate(folder)
    if '--write' in sys.argv:
        for k,v in result.items():
            (folder/k).write_bytes(v.encode())
    print(result['summary.json'],end='')
