"""Map model page IDs back to source manifests without copying page content."""
from collections import Counter,defaultdict
from audit64 import table, spec
from .data import job_list


def lineage():
    totals=Counter()
    groups=defaultdict(set)
    index=[]
    def add(split,source,packet,d):
        i=totals[split]
        totals[split]+=d['pages']
        groups[d['issuer']].add(split)
        index.append(dict(split=split,source=source,packet=packet,key=d['key'],
                          issuer=d['issuer'],first0=i,last0=totals[split]-1))
    for meta,_,_ in job_list():
        for d in meta['docs']:
            add(meta['split'],meta['source'],meta['packet'],d)
    s=spec()
    for i,g in enumerate(s['packets'],1):
        for k in g:
            add('test' if len(g)>1 else 'long','64/plan',i,dict(s['docs'][k],key=k))
    if any(len(v)!=1 for v in groups.values()):
        raise ValueError('shared source identifier')
    return table(index)


if __name__=='__main__':
    print(lineage(),end='')
