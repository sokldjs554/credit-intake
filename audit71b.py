"""Confirmation audit. Verify 71 unchanged before evaluating 71B."""
from collections import defaultdict
from math import ceil,isfinite
from pathlib import Path
from statistics import median
import json,sys
from audit71 import rows,table,analyze,qualifies,paired,checks as verify71,collect as common,jobs as previous
from stage71b.policy import refine
from stage71b.dev import records
from stage71b.plan import R,jobs

def checks(r):
    old=verify71(dict(r,new=r['first71']))
    if refine(r)!=r['new']:
        raise ValueError('confirmation mismatch')
    for a,b,z in zip(r['first71'],r['new'],r['z'],strict=True):
        if (a['review'] or b['split']!=a['split'] or b['split']!=int(z>=0)) and not b['review']:
            raise ValueError('lost marker')
        if b['decision']!=(None if b['review'] else b['split']):
            raise ValueError('unexpected decision')
    return dict(old,new=r['new'])

def collect(stream,expected):
    return common(stream,expected,checks)

def development():
    return collect((dict(r,new=refine(r)) for r in records()),previous())

def build(path=R/'output.jsonl'):
    stream=rows(path)
    groups=collect(stream,jobs())
    first=common((dict(r,new=r['first71']) for r in stream),jobs())
    def stable(r):
        return {k:v for k,v in r.items() if k!='group' and not k.endswith('_ms')}
    if [stable(r) for r in stream if r['group']=='original']!=[stable(r) for r in stream if r['group']=='repeat']:
        raise ValueError('different repeat')
    tables=defaultdict(list)
    improved=False
    eligible=True
    for v,packets in groups.items():
        stats=analyze(packets)
        for name,t in zip(['comparison','budgets','boundaries','documents','review'],stats[:-1],strict=True):
            tables[name].extend(t)
        prior=analyze(first[v])
        for name,t in [('comparison',prior[0]),('budgets',prior[1])]:
            tables[name].extend(dict(a,method='first71') for a in t if a['method']=='new')
        tables['paired'].append(paired(v,stats[-1]))
        tables['loans'].extend(analyze([p for p in packets if p[0]['packet'] ==11])[0])
        test=qualifies(stats)
        tables['gates'].append(test)
        if v in ('jpeg','low','skew'):
            improved |= test['p20_gain']>0
        eligible &= all(test[k] for k in ('docs','applications','silent_free','no_more_lost','no_more_pending'))
        sample=[r for r in stream if r['group']==v]
        for tag in ('shared','additional','combined'):
            ts=sorted(r['shared_ms']+r['additional_ms'] if tag=='combined' else r[tag+'_ms'] for r in sample)
            if any(not isfinite(t) or t<=0 for t in ts):
                raise ValueError('timing')
            tables['timing'].append(dict(group=v,step=tag,n=len(ts),p50_ms=round(median(ts),4),
                                         p95_ms=round(ts[ceil(.95*len(ts))-1],4)))
    regression=True
    for v,packets in development().items():
        stats=analyze(packets)
        c,b,e,*_=stats
        roster=next(a for a in e if a['packet']==20 and a['right']==(5 if v=='reordered' else 6))
        regression &= roster['new']==roster['y']==0 and roster['new_flag']==1
        if v in ('original','jpeg','low','skew'):
            regression &= qualifies(stats)['no_more_pending']
        tables['development'].extend(c)
        tables['dev_budgets'].extend(b)
        tables['regression'].extend(a for a in e if a['new']!=a['y'] or a['guard']!=a['y'])
    summary=dict(repeat=True,regression=regression,improved_scan_budget=improved,
                 eligible=bool(eligible and improved and regression),automatic_registration=False)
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
