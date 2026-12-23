"""Rebuild tables from frozen logits. All scoring runs offline without PyTorch."""
import json
import sys
from collections import Counter,defaultdict
from pathlib import Path
from audit60 import rows,measure,table,times
from stage64.calibrate import apply,metrics
from stage65.plan import R,jobs,accept
from stage65.policy import guard,propose,band
from stage65.review import queue


def reconstruct(old,new,ab,prior,params):
    if not old['ocr']==new['ocr']==ab['ocr'] or new['logits']!=ab['logits']['sequence']:
        raise ValueError('input or independent logit mismatch')
    out={'fusion':[apply(x,prior['fusion']['policy']) for x in old['logits']],
         'vit_text':[apply(x,prior['vit_text']['policy']) for x in ab['logits']['vit_text']]}
    for name in ('local','uniform','sequence'):
        out[name]=propose(ab['logits'][name],params[name]['policy'])
    out['guarded']=guard(out['sequence'],new['hints'])
    if out['guarded']!=new['outputs'] or out['fusion']!=old['outputs']:
        raise ValueError('decision drift')
    return out


def slices(docs):
    result=[]
    for group in ('original','reordered','jpeg'):
        data=[d for d in docs if d['group']==group]
        for subset in ['application_multi','other_multi','single',*sorted({d['issuer'] for d in data})]:
            a=[d for d in data if subset in (d['category'],d['issuer'])]
            result.append(dict(group=group,subset=subset,docs=len(a),
                               fusion=sum(d['fusion'] for d in a),guarded=sum(d['guarded'] for d in a),
                               recovered=sum(d['guarded']>d['fusion'] for d in a),
                               lost=sum(d['guarded']<d['fusion'] for d in a)))
    return table(result)


def aggregate(folder=R):
    prior=json.loads((R.parent/'64/training.json').read_bytes())['variants']
    params=json.loads((R/'training.json').read_bytes())['variants']
    streams=[rows(folder/(name+'.jsonl')) for name in ('fusion','sequence','controls')]
    counts=defaultdict(lambda:defaultdict(Counter))
    latency=defaultdict(lambda:defaultdict(list))
    peak=defaultdict(Counter)
    cal=defaultdict(list)
    docs,edges,timing=[],[],[]
    cache={}
    for (v,i,s,g),old,new,ab in zip(jobs(),*streams,strict=True):
        if any((x['variant'],x['packet'])!=(v,i) for x in (old,new,ab)):
            raise ValueError('order mismatch')
        output=reconstruct(old,new,ab,prior,params)
        if v=='original':
            cache[i]=output
        if v=='repeat' and cache[i]!=output:
            raise ValueError('unstable repeat')
        group=('long_' if len(g)==1 else '')+v
        meta=dict(group=group,packet=i)
        truth=[dict(key=k,**s['docs'][k]) for k in g]
        failed={}
        for mode,items in output.items():
            c,detail=measure(truth,items)
            counts[group][mode].update(c)
            failed[mode]=set(detail['failed'])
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
        for j,e in enumerate(output['guarded'],2):
            y=int(j in first)
            edges.append(dict(**meta,right=j,truth=y,**{k:r[j-2]['split'] for k,r in output.items()},
                old_review=int(old['outputs'][j-2]['review']),review=int(e['review']),
                reason=e['reason'],conflict=int(e['conflict']),p_model=e['p'],decision=e['decision']))
            for method,ls in output.items():
                if method=='guarded':
                    continue # the model's probability is not the adjusted rule decision
                item=ls[j-2]
                for bin_name in ('all',band(start-1)):
                    cal[group,method,bin_name].append((item['raw'],item['p'],y))
        ms={}
        for mode,r in [('fusion',old),('guarded',new)]:
            if r['total_ms']<r['read_ms']+r['model_ms']:
                raise ValueError('timing mismatch')
            for k in ('read_ms','model_ms','total_ms'):
                ms[mode+'_'+k]=r[k]
            for k,n in r['peak'].items():
                peak[mode][k]=max(peak[mode][k],n)
        timing.append(dict(**meta,ocr=new['ocr'],**ms))
        for kind in [group]+(['paired'] if group in ('original','repeat') else []):
            for k,n in ms.items():
                latency[kind][k].append(n)
    comp=[]
    for g,by_method in counts.items():
        for m,c in by_method.items():
            errors=c['silent']+c['silent_fp']
            passed=c['edges']-c['review']
            comp.append(dict(group=g,method=m,**{k:c[k] for k in (
                'docs','exact_docs','multi_doc','multi_hit','multi','multi_exact','multi_uncut',
                'edges','fn','fp','review','silent','silent_fp','exact_packet','packets')},
                unflagged_errors=errors,risk=round(errors/passed,6) if passed else None))
    calibration=[]
    for (g,m,b),x in cal.items():
        raw=metrics([(r,y) for r,p,y in x])
        after=metrics([(p,y) for r,p,y in x])
        calibration.append(dict(group=g,model=m,band=b,n=len(x),raw_brier=raw['brier'],
                                brier=after['brier'],raw_ece=raw['ece'],ece=after['ece']))
    cost={k:{m:times(a) for m,a in v.items()} for k,v in latency.items()}
    gate={v:accept(counts[v]['fusion'],counts[v]['guarded']) for v in ('original','jpeg')}
    gate['long']=all(counts[g]['guarded']['fp']==0 for g in ('long_original','long_jpeg'))
    paired=cost['paired']
    budget=dict(time=paired['guarded_total_ms']['median']<=1.1*paired['fusion_total_ms']['median'],
                rss=peak['guarded']['self_kib']<=1.1*peak['fusion']['self_kib'])
    result=dict(counts=counts,latency=cost,peak=peak,gate=gate,budget=budget,
                eligible=all(gate.values()) and all(budget.values()),automatic_registration=False)
    return {'summary.json':json.dumps(result,indent=2)+'\n','comparison.csv':table(comp),
            'slices.csv':slices(docs),'documents.csv':table(docs),'boundaries.csv':table(edges),
            'calibration.csv':table(calibration),'timing.csv':table(timing),
            'review.csv':table(list(queue(streams[1])))}


if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else R
    results=aggregate(folder)
    if '--write' in sys.argv:
        for name,data in results.items():
            (folder/name).write_bytes(data.encode())
    print(results['summary.json'],end='')
