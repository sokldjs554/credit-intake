"""Offline audit of frozen predictions. No OCR or framework dependency."""
import sys,json
from pathlib import Path
from collections import Counter,defaultdict
from math import isfinite
from statistics import median
from itertools import permutations
from audit71 import collect, paired, qualifies, rows, table
from audit74 import stable
from audit75 import analyze, check as check75
from stage75.plan import R as prior, jobs as prior_jobs
from stage75.policy import apply,serial
from stage76.plan import R,jobs
from stage76.policy import revise
from stage76.budget import triage

SCANS=('jpeg','low','skew')


def check(r):
    ref=check75(dict(r,new=r['prior75'],regions=r['prior_regions']))
    check75(dict(r,new=r['fast_only']))
    if revise(r)!=r['new']:
        raise ValueError('76 proposals changed')
    for fast,new in zip(r['fast_only'],r['new'],strict=True):
        if (fast['review'] or new['split']!=fast['split']) and not new['review']:
            raise ValueError('review flag cleared')
        if new['review']!=(new['decision'] is None):
            raise ValueError('invalid decision')
    return dict(ref,guard=r['prior75'],new=r['new'])


def development():
    it=iter(rows(R/'dev.jsonl'))
    inputs=[]
    expected=[]
    for r,job in zip(rows(prior/'output.jsonl'),prior_jobs(),strict=True):
        if r['group']=='repeat':
            continue
        v,i,regions,ms=next(it)
        if (v,i)!=job[:2]:
            raise ValueError('dev order')
        expected.append(job)
        a=dict(r,prior75=r['new'],prior_regions=r['regions'],regions=regions,
               prior_label_ms=r['label_ms'],label_ms=ms)
        inputs.append(dict(a,fast_only=apply(a),new=revise(a)))
    if next(it,None) is not None:
        raise ValueError('unexpected dev input')
    return inputs,expected


def number_metrics(data,expected,t):
    truth=json.loads((R/'numbers.json').read_bytes())
    counts=defaultdict(Counter)
    for r,(v,i,s,g) in zip(data,expected,strict=True):
        labels=sum([truth[k] for k in g],[])
        for j,(target,e,b,a) in enumerate(zip(labels,r['evidence'],r['prior_regions'],r['regions'],strict=True),1):
            raw=str(e['number']) if e['number'] else ''
            pred=[raw,raw or serial(b['code']),raw or serial(a['code'])]
            t['regions'].append(dict(group=v,packet=i,page=j,target=target,base=raw,
                before=pred[1],after=pred[2],prior_code=b['code'],**a))
            for m,out in zip(('74','75','76'),pred,strict=True):
                key=('correct' if out==target else 'wrong' if out else 'empty') if target else ('fp' if out else 'negative')
                counts[v,m][key]+=1
    for (v,m),c in counts.items():
        t['numbers'].append(dict(group=v,method=m,**{k:c[k] for k in ('correct','wrong','empty','fp','negative')}))


def timing(v,batch,t):
    for m in ('74','75','76'):
        times=[r['elapsed_ms'][m] for r in batch]
        if not all(isfinite(x) and x>0 for x in times):
            raise ValueError('missing elapsed time')
        label=[0 if m=='74' else r['prior_label_ms' if m=='75' else 'label_ms'] for r in batch]
        calls=sum(sum(a['calls'] for a in r['regions' if m=='76' else 'prior_regions']) for r in batch) if m!='74' else 0
        t['timing'].append(dict(group=v,method=m,packets=len(batch),title_calls=sum(sum(r['calls']) for r in batch),
            region_calls=calls,total_ms=round(sum(times),3),p50_ms=round(median(times),3),
            model_p50_ms=round(median(r['forward_ms'][m] for r in batch),3),
            region_ms=round(sum(label),3),region_p50_ms=round(median(label),3)))


def evaluate(data,expected,t,prefix=''):
    groups=collect(data,expected,check)
    for name,key in [('74','old'),('pool_only','fast_only')]:
        def variant(r):
            return dict(check(r),new=r[key])
        for g in collect(data,expected,variant).values():
            c,b,*_=analyze(g)
            t[prefix+'comparison'].append(dict(c[-1],method=name))
            t[prefix+'budgets'].extend(dict(x,method=name) for x in b if x['method']=='new')
    for v,g in groups.items():
        stats=analyze(g)
        for name,items in zip(['comparison','budgets','boundaries','documents','review'],stats[:-1],strict=True):
            t[prefix+name].extend(items)
        batch=[r for r in data if r['group']==v]
        q=triage(batch)
        for k in ('review_now','waiting'):
            t[prefix+'queue'].extend(q[k])
        chosen={(e['packet'],e['right']) for e in stats[2] if e['new_p20']}
        if chosen!={(e['packet'],e['right']) for e in q['review_now']}:
            raise ValueError('different review queue')
        if prefix:
            continue
        for e in stats[2]:
            r=batch[e['packet']-1]
            j=e['right']-1
            e.update(earlier=r['old'][j-1]['split'],fast_only=r['fast_only'][j-1]['split'],
                     number=r['evidence'][j]['number'],extra=r['regions'][j]['code'])
        t['paired'].append(paired(v,stats[-1]))
        t['gates'].append(qualifies(stats))
        timing(v,batch,t)
        for meta,seq,docs in g:
            items=[d for d in stats[3] if d['packet']==meta['packet']]
            sel=[a for a,d in zip(items,docs,strict=True) if d['pages']>1 and d['kind']=='application']
            t['issuers'].append(dict(**meta,docs=len(items),before=sum(d['guard'] for d in items),
                after=sum(d['new'] for d in items),multi=len(sel),before_multi=sum(d['guard'] for d in sel),
                after_multi=sum(d['new'] for d in sel),outside=stats[-1][meta['issuer']]['new_miss']))


def build(path=R/'output.jsonl'):
    data=rows(path)
    orders=list(permutations(('74','75','76')))
    for j,r in enumerate(data):
        if tuple(r['sequence'])!=orders[j%6]:
            raise ValueError('unexpected order')
    def outcomes(v):
        return [stable({k:x for k,x in r.items() if k!='sequence'}) for r in data if r['group']==v]
    repeat=outcomes('original')==outcomes('repeat')
    t=defaultdict(list)
    dev,refs=development()
    evaluate(dev,refs,t,'dev_')
    expected=list(jobs())
    evaluate(data,expected,t)
    number_metrics(data,expected,t)
    edges=[a for a in t['boundaries'] if a['group']!='repeat']
    t['changes']=[a for a in edges if a['guard']!=a['new']]
    t['outside']=[a for a in edges if a['new']!=a['y'] and not a['new_p20']]
    t['silent']=[a for a in edges if a['new']!=a['y'] and not a['new_flag']]
    t['pending']=[a for a in edges if a['new']!=a['y']]
    devok={a['group'] for a in t['dev_boundaries'] if a['packet']==5 and a['right']==4
           and a['new']==a['y']!=a['guard'] and a['new_flag']}>=set(SCANS)
    ok=all(all(g[k] for k in ('docs','applications','silent_free','no_more_lost','no_more_pending')) for g in t['gates'])
    def total(m,k):
        return round(sum(a[k] for a in t['timing'] if a['group'] in SCANS and a['method']==m),3)
    times={m:total(m,'total_ms') for m in ('74','75','76')}
    extra={m:total(m,'region_ms') for m in ('75','76')}
    speed=times['76']<times['75'] and times['76']<=1.15*times['74'] and extra['76']<extra['75']
    same=all(r['prior_regions']==r['regions'] for r in data)
    number_ok=not any(e['before']!=e['after'] and e['after'] and e['after']!=e['target'] for e in t['regions'])
    summary=dict(repeat=repeat,regression=devok,dev_regions_equal=all(r['prior_regions']==r['regions'] for r in dev),
          regions_equal=same,no_new_misread=number_ok,scan_ms=times,region_ms=extra,backend=data[0]['backend'],
          init_ms=round(data[0]['pool_init_ms'],3),speed=speed,quality=ok,
          eligible=devok and ok and repeat and number_ok and speed,automatic_registration=False)
    files={k+'.csv':table(v).replace('lost70,fixed70','lost_baseline,fixed_baseline') for k,v in t.items() if v}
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
