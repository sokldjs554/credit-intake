"""Independent re-score. In tables guard means 71C and new means 72."""
from collections import defaultdict
from math import ceil,isfinite
from pathlib import Path
from statistics import median
import json,sys
from audit71 import rows,table,analyze,qualifies,paired,collect
from audit71c import checks as verify,jobs as oldjobs
from stage72.policy import decide
from stage72.plan import R,jobs
from stage72.queue import schedule

def checks(r):
    base=verify(dict(r,new=r['prev']))
    if r['new']!=decide(r):
        raise ValueError('incorrect 72 proposal')
    for b,e,z in zip(r['prev'],r['new'],r['z'],strict=True):
        if (b['review'] or e['split']!=b['split'] or e['split']!=int(z>=0)) and not e['review']:
            raise ValueError('missing review')
        if e['decision']!=(None if e['review'] else e['split']):
            raise ValueError('unexpected release')
    return dict(base,guard=r['prev'],new=r['new'])

def development():
    for r,(group,i,ev) in zip(rows(R.parent/'71c/output.jsonl'),rows(R/'dev.jsonl'),strict=True):
        if (r['group'],r['packet'])!=(group,i):
            raise ValueError('development order')
        r['prev']=r.pop('new')
        r['evidence']=ev
        r['new']=decide(r)
        yield r

def summarize(tables,stream,expected,dev=False):
    groups=collect(stream,expected,checks)
    original=collect((dict(r,new=r['prev']) for r in stream),expected_factory(dev),verify)
    prefix='dev_' if dev else ''
    def stable(r):
        return {k:v for k,v in r.items() if k!='group' and not k.endswith('_ms')}
    if [stable(r) for r in stream if r['group']=='original']!=[stable(r) for r in stream if r['group']=='repeat']:
        raise ValueError('different repeat')
    for v,packets in groups.items():
        stats=analyze(packets)
        for name,t in zip(['comparison','budgets','boundaries','documents','review'],stats[:-1],strict=True):
            tables[prefix+name].extend(t)
        for name,t in zip(['comparison','budgets'],analyze(original[v])[:2]):
            for a in t:
                if a['method']=='guard':
                    item=dict(a,method='stage70')
                    if name=='comparison':
                        item.update(lost70=sum(e['guard']['split']==e['y']!=e['new']['split'] for _,seq,_ in original[v] for e in seq),
                                    fixed70=sum(e['guard']['split']!=e['y']==e['new']['split'] for _,seq,_ in original[v] for e in seq))
                    tables[prefix+name].append(item)
        if dev:
            tables['saha'].extend(analyze(packets[:1])[0])
            tables['regression'].extend(a for a in stats[2] if a['new']!=a['y'] or a['guard']!=a['y'])
            continue
        tables['paired'].append(paired(v,stats[-1]))
        tables['loans'].extend(analyze(packets[:3])[0])
        tables['gates'].append(qualifies(stats))
        sample=[r for r in stream if r['group']==v]
        cap=len(stats[2])//5
        queue=schedule(sample,cap)
        tables['queue'].extend(queue)
        if {(a['packet'],a['right']) for a in queue[:cap]}!={(a['packet'],a['right']) for a in stats[2] if a['new_p20'] and a['new_flag']}:
            raise ValueError('queue differs from benchmark')
        for fields in [('shared','additional'),('recovery',),('shared','additional','recovery')]:
            ts=sorted(sum(r[k+'_ms'] for k in fields) for r in sample)
            if any(not isfinite(t) or t<=0 for t in ts):
                raise ValueError('timing')
            tables['timing'].append(dict(group=v,step={1:'extra72',2:'71c',3:'72'}[len(fields)],
                n=len(ts),p50_ms=round(median(ts),4),p95_ms=round(ts[ceil(.95*len(ts))-1],4)))
    for r in stream:
        for j,e in enumerate(r['evidence'],1):
            tables[prefix+'headers'].append(dict(group=r['group'],packet=r['packet'],page=j,**e))

def expected_factory(dev):
    return oldjobs() if dev else jobs()

def build(path=R/'output.jsonl'):
    tables=defaultdict(list)
    summarize(tables,list(development()),oldjobs(),True)
    summarize(tables,rows(path),jobs())
    regression=all(e['exact_docs']==3 for e in tables['saha'] if e['method']=='new')
    skew=next(e for e in tables['dev_headers'] if (e['group'],e['packet'],e['page'])==('skew',10,5))
    regression &= skew['aligned'] and skew['base_number']==0 and skew['band_number']==4 and skew['proof']
    for j in (4,5,6):
        row=next(e for e in tables['dev_boundaries'] if (e['group'],e['packet'],e['right'])==('skew',10,j))
        regression &= row['new']==row['y']==row['new_flag']==1
    passed=all(all(g[k] for k in ('docs','applications','silent_free','no_more_lost','no_more_pending')) for g in tables['gates'])
    gain=any(g['p20_gain']>0 for g in tables['gates'] if g['group'] in ('jpeg','low','skew'))
    summary=dict(repeat=True,regression=regression,improved_scan_budget=gain,
                 eligible=bool(passed and gain and regression),automatic_registration=False)
    files={k+'.csv':table(v).replace('lost70,fixed70','lost_baseline,fixed_baseline') for k,v in tables.items()}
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
