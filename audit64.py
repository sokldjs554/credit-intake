"""Replay locked measurements without any model or original PDF."""
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import sys
from audit59 import validate
from audit60 import table, measure, rows, times
from stage64.calibrate import apply, metrics

R = Path(__file__).resolve().parent/'records/64'


def spec():
    raw=(R/'plan.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!='7f3e71573a712f620c9d615dd4fcdb59a43ac1800e879eead4e576555555b64b':
        raise ValueError("source plan altered")
    s=json.loads(raw)
    validate(s)
    return s


def jobs():
    s=spec()
    for variant in ('original','repeat','reordered','jpeg'):
        for i,g in enumerate(s['packets'],1):
            if len(g)==1 and variant=='reordered':
                continue
            yield variant,i,s,(g[1:]+g[:1] if variant=='reordered' else g)


def eligible(count,baseline):
    return (count['exact_docs']>baseline['exact_docs']
            and count['fp']<=baseline['fp'] and count['fn']<=baseline['fn']
            and not count['silent'] and not count['silent_fp']
            and count['review']*10<=count['edges']*3)


def aggregate(root=R):
    log=json.loads((R/'training.json').read_bytes())
    variants=log['variants']
    groups=defaultdict(lambda:defaultdict(Counter))
    timings=defaultdict(lambda:defaultdict(list))
    reliability=defaultdict(lambda:defaultdict(list))
    comparisons,edges,documents,review,stage_ms=[],[],[],[],[]
    original={}
    peak=defaultdict(Counter)
    streams=[rows(root/(engine+'.jsonl')) for engine in ('legacy','fusion','variants')]
    for task,base,candidate,all_models in zip(jobs(),*streams,strict=True):
        v,i,s,g=task
        if any((r['variant'],r['packet'])!=(v,i) for r in (base,candidate,all_models)):
            raise ValueError("input order")
        if set(all_models['logits'])!=set(variants):
            raise ValueError("missing model")
        if candidate['logits']!=all_models['logits']['fusion'] or candidate['ocr']!=all_models['ocr']:
            raise ValueError("independent forward mismatch")
        methods={m:[apply(z,entry['policy']) for z in all_models['logits'][m]]
                 for m,entry in variants.items()}
        if candidate['outputs']!=methods['fusion']:
            raise ValueError("probability mismatch")
        methods['uncalibrated']=[dict(split=int(x['raw']>=.5),review=False)
                                 for x in methods['fusion']]
        methods['legacy']=base['edges']
        methods['every']=[dict(split=1,review=False) for _ in base['edges']]
        if v=='repeat' and methods!=original[i]:
            raise ValueError("repeat changed")
        if v=='original':
            original[i]=methods
        label=v if len(g)>1 else 'long_'+v
        meta=dict(group=label,packet=i)
        docs=[dict(s['docs'][k],key=k)for k in g]
        failed={}
        for mode,y in methods.items():
            c,detail=measure(docs,y)
            groups[label][mode].update(c)
            failed[mode]=detail['failed']
        starts=set()
        start=1
        for d in docs:
            starts.add(start)
            documents.append(dict(**meta,key=d['key'],issuer=d['issuer'],title=d['title'],
                                  first=start,last=start+d['pages']-1,
                                  **{m:int(d['key'] not in f) for m,f in failed.items()}))
            start+=d['pages']
        for p,item in enumerate(methods['fusion'],2):
            truth=int(p in starts)
            prev=base['edges'][p-2]
            edges.append(dict(**meta,right=p,truth=truth,legacy=prev['split'],
                              old_review=int(prev['review']),fusion=item['split'],
                              raw=item['raw'],calibrated=item['p'],review=int(item['review'])))
            if item['review']:
                review.append(dict(**meta,left=p-1,right=p,p_start=item['p'],
                                   proposal=item['split'],decision=None))
            for m in variants:
                x=methods[m][p-2]
                reliability[label][m].append((x['raw'],x['p'],truth))
        for engine,r in [('legacy',base),('fusion',candidate)]:
            for field in ('self_kib','child_kib'):
                peak[engine][field]=max(peak[engine][field],r['peak'][field])
        if candidate['total_ms'] < candidate['model_ms']+candidate['read_ms']:
            raise ValueError('bad clock')
        row=dict(legacy_ms=base['ms'],fusion_ms=candidate['total_ms'],
                 read_ms=candidate['read_ms'],model_ms=candidate['model_ms'])
        stage_ms.append(dict(**meta,**row,ocr=candidate['ocr'],**{
            m+'_forward':a for m,a in all_models['forward_ms'].items()}))
        for key in [label]+(['paired'] if label in ('original','repeat') else []):
            for m,a in row.items():
                timings[key][m].append(a)
            for m,a in all_models['forward_ms'].items():
                timings[key][m+'_forward'].append(a)
    for label,bundle in groups.items():
        for m,c in bundle.items():
            residual=c['silent']+c['silent_fp']
            accepted=c['edges']-c['review']
            comparisons.append(dict(group=label,method=m,**{k:c[k]for k in
                ('docs','exact_docs','multi_doc','multi_hit','edges','fn','fp','review',
                 'silent','silent_fp','packets','exact_packet')},unflagged_errors=residual,
                unflagged_rate=round(residual/accepted,6) if accepted else None))
    cal=[]
    for label,bundle in reliability.items():
        for method,x in bundle.items():
            before=metrics([(a,t)for a,b,t in x])
            after=metrics([(b,t)for a,b,t in x])
            cal.append(dict(group=label,method=method,raw_brier=before['brier'],
                            brier=after['brier'],raw_ece=before['ece'],ece=after['ece']))
    gates={v:eligible(groups[v]['fusion'],groups[v]['legacy']) for v in ('original','jpeg')}
    cost={k:{m:times(a)for m,a in v.items()}for k,v in timings.items()}
    summary=dict(counts=groups,latency=cost,memory=peak,gate=gates,automatic_registration=False)
    # Post-evaluation descriptive slices only. Excluded from model choice and gates.
    slices=[]
    for label in ('original','reordered','jpeg'):
        base=[r for r in documents if r['group']==label]
        by_issuer=sorted({r['issuer'] for r in base})
        for key in ['multi_application','multi_other','one_page']+by_issuer:
            subset=[]
            for r in base:
                category=('one_page' if r['first']==r['last'] else
                          'multi_application' if '신청서' in r['title'] else 'multi_other')
                if key in (r['issuer'],category):
                    subset.append(r)
            slices.append(dict(group=label,subset=key,docs=len(subset),
                               legacy=sum(r['legacy'] for r in subset),
                               fusion=sum(r['fusion'] for r in subset),
                               recovered=sum(r['fusion']>r['legacy'] for r in subset),
                               lost=sum(r['fusion']<r['legacy'] for r in subset)))
    return {'slices.csv':table(slices),'summary.json':json.dumps(summary,indent=2)+'\n','comparison.csv':table(comparisons),
            'documents.csv':table(documents),'boundaries.csv':table(edges),'timing.csv':table(stage_ms),
            'review.csv':table(review),'calibration.csv':table(cal)}


if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else R
    result=aggregate(folder)
    if '--write' in sys.argv:
        for k,v in result.items():
            (folder/k).write_bytes(v.encode())
    print(result['summary.json'],end='')
