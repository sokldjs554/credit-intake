"""Do not count constrained scores as parseable text. Require an actual A/B top token."""
import json,sys
from pathlib import Path
from importlib import import_module
from .vision import decide


def decode(evidence):
    a,b=evidence
    if any(x['top'] not in ('A','B') for x in evidence):
        return None,None,None,None
    first,second=int(a['top']=='A'),int(b['top']=='B')
    value=decide(a['a']-a['b'],b['a']-b['b'])['margin']+.625
    return first,second,first if first==second else None,int(value>0) if abs(value)>=.0625 else None


def score(spec,src):
    rows=[]
    source=iter(map(json.loads,src.read_text().splitlines()))
    for v,i,s,g in spec.jobs():
        if v!='original':continue
        truth=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])
        for j in sorted({2,len(truth)//2+1,len(truth)}):
            r=next(source)
            if (r['packet'],r['right'])!=(i,j):raise ValueError('wrong VLM order')
            first,second,agree,cal=decode(r['evidence'])
            rows.append(dict(packet=i,right=j,truth=truth[j-1],first=first,second=second,agree=agree,cal=cal))
    if next(source,None):raise ValueError('excess observations')
    def count(xs):
        out=dict(n=len(xs),starts=sum(x['truth'] for x in xs))
        for k in ('first','second','agree','cal'):
            out[k]=dict(correct=sum(x[k]==x['truth'] for x in xs),wrong=sum(x[k]==1-x['truth'] for x in xs),
                        held=sum(x[k] is None for x in xs),true_start=sum(x[k]==x['truth']==1 for x in xs))
        return out
    return dict(all=count(rows),first_three=count([x for x in rows if x['packet']<=3]),rows=rows)


if __name__=='__main__':
    print(json.dumps(score(import_module('stage'+sys.argv[1]+'.plan'),Path(sys.argv[2])),indent=2))
