"""72B after retiring 72 to development. Tables use guard=72, new=72B."""
from pathlib import Path
from collections import defaultdict
from statistics import median
import json,sys
from audit72 import R as prior, checks as check72, development, rows,table,collect,analyze,qualifies,oldjobs,jobs as first
from stage72b.policy import refine
from stage72b.queue import schedule
from stage72b.plan import R,jobs

def checks(r):
    base=check72(dict(r,new=r['a72']))
    if r['new']!=refine(r):
        raise ValueError('72B mismatch')
    return dict(base,guard=r['a72'],new=r['new'])

def regress(tag):
    stream=development() if tag=='d' else rows(prior/'output.jsonl')
    for r,(v,i,m) in zip(stream,rows(R/f'dev-{tag}.jsonl'),strict=True):
        if (r['group'],r['packet'])!=(v,i):
            raise ValueError('order')
        r.update(markers=m,a72=r['new'])
        yield dict(r,new=refine(r))

def build(path=R/'output.jsonl'):
    data=rows(path)
    def stable(v):
        return [{k:a for k,a in r.items() if k!='group' and not k.endswith('_ms')} for r in data if r['group']==v]
    if stable('original')!=stable('repeat'):
        raise ValueError('repeat')
    t=defaultdict(list)
    regression=True
    for tag,stream,job in [('dev71c_',regress('d'),oldjobs),('dev72_',regress('a'),first),('',data,jobs)]:
        for v,packets in collect(stream,job(),checks).items():
            stats=analyze(packets)
            for k,a in zip(['comparison','budgets','boundaries','documents','review'],stats[:-1],strict=True):
                t[tag+k].extend(a)
            if tag:
                if tag=='dev71c_':
                    regression &= analyze(packets[:1])[0][-1]['exact_docs']==3
                if tag=='dev72_' and v=='skew':
                    regression &= stats[2][0]['new']==0 and stats[2][0]['new_flag']==1
                continue
            t['gates'].append(qualifies(stats))
            sample=[r for r in data if r['group']==v]
            t['queue'].extend(schedule(sample,len(stats[2])//5))
            durations=[sum(r[k+'_ms'] for k in ('shared','additional','recovery','confirmation')) for r in sample]
            t['timing'].append(dict(group=v,n=len(sample),p50_ms=round(median(durations),4),max_ms=round(max(durations),4)))
    gates=t['gates']
    summary=dict(repeat=True,regression=regression,
                 noninferior_counts=all(all(g[k] for k in ('docs','applications','silent_free','no_more_lost','no_more_pending')) for g in gates),
                 changed=sum(a['guard']!=a['new'] for a in t['boundaries'] if a['group']!='repeat'),
                 automatic_registration=False)
    out={k+'.csv':table(v).replace('lost70,fixed70','lost_baseline,fixed_baseline') for k,v in t.items()}
    out['summary.json']=json.dumps(summary,indent=2)+'\n'
    return out

if __name__=='__main__':
    files=build(Path(sys.argv[1]) if len(sys.argv)>1 else R/'output.jsonl')
    if len(sys.argv)>2:
        dest=Path(sys.argv[2])
        dest.mkdir(exist_ok=True)
        for k,v in files.items():
            with (dest/k).open('x',encoding='utf8',newline='') as f:
                f.write(v)
    print(files['summary.json'])
