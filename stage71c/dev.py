"""Stage 71B has become a regression set. Save binary cues only."""
import json
from pathlib import Path
from stage71b.plan import R as prev,jobs,spec
from stage71c.policy import signals
from audit71 import rows
R=prev.parent/'71c'

def prepare(path):
    s=spec()
    with (R/'links.jsonl').open('x') as out:
        for tag,i,v,x in rows(path):
            if tag!='71b':
                raise ValueError('expected stage 71')
            print(json.dumps([i,v,signals(x)],separators=(',',':')),file=out)
            if v=='original':
                n=s['docs'][s['packets'][i-1][0]]['pages']
                print(json.dumps([i,'reordered',signals(x[n:]+x[:n])],separators=(',',':')),file=out)

def records():
    cache={(i,v):x for i,v,x in rows(R/'links.jsonl')}
    for r in rows(prev/'output.jsonl'):
        i,v=r['packet'],r['group']
        r['scope']=cache[i,'original' if v=='repeat' else v]
        r['second71']=r.pop('new')
        yield r
