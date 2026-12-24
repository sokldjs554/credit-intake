"""Confirmation audit. Verify 71B unchanged before evaluating 71C."""
from collections import defaultdict
from math import ceil,isfinite
from pathlib import Path
from statistics import median
import json,sys
from audit71 import rows,table,analyze,qualifies,paired,collect as common
from audit71b import checks as verify71,jobs as previous,collect as previous_collect
from stage71b.dev import records as older_records
from stage71b.policy import refine as second
from stage71c.policy import refine
from stage71c.dev import records
from stage71c.plan import R,jobs

def checks(r):
    old=verify71(dict(r,new=r['second71']))
    if refine(r)!=r['new']:
        raise ValueError('confirmation mismatch')
    for a,b,z in zip(r['second71'],r['new'],r['z'],strict=True):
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
    first=previous_collect((dict(r,new=r['second71']) for r in stream),jobs())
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
            tables[name].extend(dict(a,method='second71') for a in t if a['method']=='new')
        tables['paired'].append(paired(v,stats[-1]))
        tables['loans'].extend(analyze([p for p in packets if p[0]['packet'] ==1])[0])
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
        if v in ('original','reordered'):
            for packet,right in [(4,7),(10,9),(10,10)]:
                row=next(a for a in e if a['packet']==packet and a['right']==right-int(v=='reordered'))
                regression &= row['new']==row['y']!=row['guard'] and row['new_flag']==1
        tables['development'].extend(c)
        tables['dev_budgets'].extend(b)
        tables['regression'].extend(a for a in e if a['new']!=a['y'] or a['guard']!=a['y'])
    scopes=dict(json.loads((R/'roster.json').read_bytes()))
    checked=set()
    for r in older_records():
        if r['packet']!=20:
            continue
        v=r['group']
        r['second71']=second(r)
        r['scope']=scopes[v]
        roster=refine(r)[4-int(v=='reordered')]
        regression &= roster['split']==0 and roster['review'] and roster['decision'] is None
        checked.add(v)
    regression &= checked==set(groups)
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
