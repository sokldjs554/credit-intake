"""Keep evaluation labels outside the scheduler and persist each pipeline stage."""
from pathlib import Path
from time import perf_counter_ns
import json
import sys
from .policy import schedule
from . import branch,plan


def replay(trace,baseline,target):
    with trace.open() as f,baseline.open() as g,target.open('x') as out:
        for line in g:
            batch=json.loads(line)
            packets=sorted({x['packet'] for x in batch['rows']})
            data=[json.loads(next(f)) for _ in packets]
            if any(r['packet']!=i or r['group']!=batch['group']
                   for r,i in zip(data,packets,strict=True)):
                raise ValueError('misordered batch')
            start=perf_counter_ns()
            rows=schedule(data,batch['rows'])
            ms=(perf_counter_ns()-start)*1e-6
            print(json.dumps(dict(group=batch['group'],rows=rows,ms=ms)),file=out)
        if next(f,None) is not None:
            raise ValueError('surplus trace')


def run(name,root,cache,dest):
    from stage105.run import collect,predict
    spec={'external':plan,'branch':branch}[name]
    dest.mkdir(parents=True,exist_ok=True)
    trace=dest/'trace.jsonl'
    base=dest/'decisions.jsonl'
    collect(spec,root,cache,trace)
    predict(trace,base)
    replay(trace,base,dest/'candidate.jsonl')


if __name__=='__main__':
    run(sys.argv[1],*map(Path,sys.argv[2:]))
