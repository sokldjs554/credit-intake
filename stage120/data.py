from importlib import import_module
from stage119.audit import read
from stage119.policy import route
from .plan import R


def batches(name,root=R):
    spec=import_module('stage'+name+'.plan')
    dest=root/({'120':'test','120b':'confirm'}.get(name,'dev'+name))
    signals=dest if name in ('120','120b') else R.parent/'119'/('final' if name=='119' else 'dev'+name)
    trace=signals if name in ('119','120','120b') else spec.R/'new'
    base=[a for a in read(signals/'legacy.jsonl') if a['mode']=='single']
    for (v,i,s,g),a,b,c,d in zip(spec.jobs(),read(signals/'visual.jsonl'),read(trace/'trace.jsonl'),
                                  base,read(dest/'vit.jsonl'),strict=True):
        if any((v,i)!=(k['group'],k['packet']) for k in (a,b,d)) or c['group']!=v:
            raise ValueError('packet order mismatch')
        prior=c['rows']
        out=route(a['scores'],b,prior)
        yield v,i,s,g,(out,d['scores'],prior,b['h'])


def reference(s,g):
    return sum(([1]+[0]*(s['docs'][key]['pages']-1) for key in g),[])[1:]
