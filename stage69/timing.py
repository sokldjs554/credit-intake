"""Check the paired timing trace. Raw timings cover the entire comparison path."""
from statistics import median
from math import isfinite,ceil
from audit60 import rows,table
from .plan import jobs,R

def summary(path):
    data=rows(path)
    expected=[(v,i) for v,i,s,g in jobs() if v!='repeat']
    if [(r['group'],r['packet']) for r in data]!=expected:
        raise ValueError('incomplete timing data')
    for r in data:
        original=r['group']=='original'
        if not (r['equal'] is True and len(r['shared'])==(2 if original else 1)
                and len(r['separate'])==(2 if original else 0)
                and all(isfinite(x) and x>0 for x in r['shared']+r['separate'])):
            raise ValueError('consistency check failed')
    samples=[r for r in data if r['group']=='original']
    stats=[]
    for name in ('separate','shared'):
        x=sorted(t for r in samples for t in r[name])
        stats.append(dict(path=name,packets=len(samples),runs=len(x),
                          p50_ms=round(median(x),4),p95_ms=round(x[ceil(.95*len(x))-1],4)))
    return table(stats)
if __name__=='__main__':
    import sys
    from pathlib import Path
    print(summary(Path(sys.argv[1]) if len(sys.argv)>1 else R/'shared.jsonl'),end='')
