"""Do not pool A and B. Only B is held out for the second policy."""
from pathlib import Path
import json,sys
from audit68 import analyze,rows,bootstrap,table,decision,queue,development,jobs as first,R as dev
from stage68b.plan import jobs,R
from stage68b.policy import decide


def regression(path=R/'context.jsonl'):
    stream=iter(rows(path))
    reports,edges=[],[]
    for stage,plans,file in [('67',development,'dev.jsonl'),('68',first,'output.jsonl')]:
        data=[]
        expected=[x for x in plans() if x[0] in ('original','reordered') and len(x[3])>1]
        for r in rows(dev/file):
            if r['group'] not in ('original','reordered'):
                continue
            meta=next(stream)
            i=r.get('i',r.get('packet'))
            if (stage,r['group'],i)!=(meta['stage'],meta['group'],meta['packet']):
                raise ValueError('wrong development inputs')
            r.update(meta,initial=r['candidate'])
            r['candidate']=decide(r)
            data.append(r)
        ss,ee,_,_=analyze(data,expected,True)
        reports.extend(dict(source=stage,**row) for row in ss)
        edges.extend(dict(source=stage,**row) for row in ee)
    if next(stream,None) is not None:
        raise ValueError('unexpected regression data')
    return reports,edges


def build(folder=R):
    stream=rows(folder/'output.jsonl')
    stats,edges,docs,timing=analyze(stream,jobs(),True)
    ds,de=regression()
    return {'comparison.csv':table(stats),'boundaries.csv':table(edges),'documents.csv':table(docs),
            'review.csv':table(list(queue(stream))),'paired.csv':bootstrap(docs),
            'components.csv':table(timing),'development.csv':table(ds),'regressions.csv':table(de),
            'summary.json':json.dumps(decision(stats),indent=2)+'\n'}


if __name__=='__main__':
    folder=Path(sys.argv[1]) if sys.argv[1:] else R
    output=build(folder)
    if '--write' in sys.argv:
        for k,t in output.items():
            (folder/k).write_bytes(t.encode())
    print(output['summary.json'],end='')
