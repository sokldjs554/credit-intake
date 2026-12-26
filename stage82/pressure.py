"""Exploratory packet-by-packet stress test. Never used for the decision gate."""
from importlib import import_module
from stage81.queue import protected
from audit81 import table,rows
from stage82.plan import R

def calculate(stage):
    sources=import_module('stage'+stage+'.plan').jobs()
    outcomes=rows(R.parent.joinpath(stage,'output.jsonl'))
    keys=[('81b','stage81b'),('82','new' if stage=='82' else 'stage82')]
    if stage=='82b':
        keys.append(('82b','new'))
    out=[]
    for r,(v,i,s,g) in zip(outcomes,sources,strict=True):
        if (v,i)!=(r['group'],r['packet']):
            raise ValueError('packet mismatch')
        if v=='repeat':
            continue
        cut=set()
        n=0
        for k in g:
            n+=s['docs'][k]['pages']
            cut.add(n+1)
        for name,key in keys:
            q=protected([r],key)
            first={x['right'] for x in q['review_now']}
            errors={j for j,e in enumerate(r[key],2) if e['split']!=(j in cut)}
            out.append(dict(group=v,packet=i,method=name,issuer=s['docs'][g[0]]['issuer'],
                       budget=q['capacity'],used=len(first),wrong=len(errors),outside=len(errors-first)))
    return table(out)

if __name__=='__main__':
    import sys
    print(calculate(sys.argv[1]),end='')
