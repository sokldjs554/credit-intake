"""Rescore earlier cohorts. They were used in policy development."""
from .risk import load, R
from .policy import rank
from .score import materialize,summary
import json,importlib
from itertools import groupby

def replay():
    model=load()
    report={}
    for name in ['82b','86','86b','86c']:
        path=R/'88/live'/(name+'.jsonl') if name!='86c' else R/'86c/output.jsonl'
        rows=[];docs=[]
        with path.open() as f:
            pairs=zip(importlib.import_module('stage'+name+'.plan').jobs(),map(json.loads,f),strict=True)
            for v,sub in groupby(pairs,lambda p:p[0][0]):
                items=list(sub)
                if v=='repeat':continue
                plan=[p for p,r in items]
                observed=[r for p,r in items]
                if any((p[0],p[1])!=(r['group'],r['packet']) for p,r in items):
                    raise ValueError('unaligned')
                group=dict(group=v,rows=rank(observed,model),
                           times=[dict(packet=r['packet'],aligned=True) for r in observed])
                a,b=materialize(group,plan)
                rows+=a;docs+=b
        report[name]=summary(rows,docs)
    return report
if __name__=='__main__':print(json.dumps(replay(),indent=2))
