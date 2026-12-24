"""Reconstruct earlier observations. Keep all scans of a packet in the same fold."""
import json
from pathlib import Path
from stage69.plan import jobs as first
from stage70.plan import jobs as second
from stage70.policy import decide as guard
from .policy import cues

R=Path(__file__).resolve().parents[1]/'records'
def lines(path):
    return map(json.loads,path.read_text(encoding='utf8').splitlines())

def prepare(cache,path):
    with path.open('x') as f:
        for tag,i,v,x in lines(cache):
            print(json.dumps([tag,i,v,cues(x)],separators=(',',':')),file=f)
            if v=='original':
                s=json.loads((R/tag/'plan.json').read_bytes())
                k=s['packets'][i-1][0]
                n=s['docs'][k]['pages']
                print(json.dumps([tag,i,'reordered',cues(x[n:]+x[:n])],separators=(',',':')),file=f)

def records():
    cache={(tag,i,v):x for tag,i,v,x in lines(R/'71/dev.jsonl')}
    extra=lines(R/'70/dev.jsonl')
    for tag,jobs in [('69',first),('70',second)]:
        for r,(v,i,s,g) in zip(lines(R/tag/'output.jsonl'),jobs(),strict=True):
            if tag=='69':
                more=next(extra)
                if (more['group'],more['packet'])!=(v,i):
                    raise ValueError('score order')
                r.update(more)
                r['guard']=guard(r)
            if v=='repeat':
                continue
            if (r['group'],r['packet'])!=(v,i):
                raise ValueError('source order')
            r['cues']=cache[tag,i,v]
            y=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            if len(y)!=len(r['z']) or len(y)!=len(r['cues']):
                raise ValueError('label alignment')
            yield tag,r,y,1/(4+int(len(g)>1))
