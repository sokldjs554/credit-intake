"""No issuer, file name, page index, or reference labels in classifier inputs."""
from importlib import import_module
from stage119.audit import read
from stage119.policy import route
from stage120.risk import review
from stage120.challenge import guard
from .plan import R


def packets(name,root=R):
    spec=import_module('stage'+name+'.plan')
    prior=R.parent/'120'
    dest=root/'test' if name=='121' else prior/({'120':'test','120b':'confirm'}.get(name,'dev'+name))
    signals=dest if name in ('120','120b','121') else R.parent/'119'/('final' if name=='119' else 'dev'+name)
    trace=signals if name in ('119','120','120b','121') else spec.R/'new'
    base=[a for a in read(signals/'legacy.jsonl') if a['mode']=='single']
    for (v,i,s,g),a,b,c,d,e,n in zip(spec.jobs(),read(signals/'visual.jsonl'),read(trace/'trace.jsonl'),
        base,read(dest/'vit.jsonl'),read(root/f'layout{name}.jsonl'),read(root/f'notice{name}.jsonl'),strict=True):
        if any((v,i)!=(k['group'],k['packet']) for k in (a,b,d,e,n)) or c['group']!=v:
            raise ValueError('order mismatch')
        yield v,i,s,g,(a['scores'],b,c['rows'],d['scores'],e['features'],n['notice'])


def inputs(scores,row,prior,vit,pages,notice):
    prev=guard(review(route(scores,row,prior),vit,prior,row['h']))
    if len(pages)!=len(prev)+1 or any(len(p)!=17 for p in pages):raise ValueError('page mismatch')
    # Relative geometry cancels common print margins and recurring table styles.
    from statistics import median
    from math import isfinite
    center=[median(a) for a in zip(*pages,strict=True)]
    f=[]
    form_seen=False
    for j,r in enumerate(prev):
        a,b=pages[j:j+2]
        h=row['h'][j]
        signs=row['signs'][j+1]
        flags=[h[k] for k in ('title','close','continued','signed','strict_number','number','prev_title','heading','section','legal','ref','back')]
        flags.extend(signs[k] for k in ('serial','form','reverse','section','sparse'))
        flags.extend(scores[j][k] for k in ('serial','standalone','closing','inside'))
        if type(notice)!=bool:raise ValueError('invalid cover')
        r['notice']=notice
        r['in_notice']=notice and not form_seen
        form_seen |= bool(scores[j]['serial'] or h['strict_number'] or h['close'] or scores[j]['standalone'])
        flags.extend([notice,r['in_notice'],notice and not form_seen,form_seen])
        local=[r[k] for k in ('prob','start','end','vit_prob','vit_start','vit_end','score')]
        local+=[prior[j]['p'],row['safe'][j]['start'],row['window'][j]['context'],row['window'][j]['single']]
        for k in ('prob','start','end','vit_prob','vit_start','vit_end','score'):
            vals=[u[k] for u in prev]
            local+=[median(vals),r[k]-median(vals)]
        z=[float(x) for x in (flags+local+b+a+[abs(v-u) for v,u in zip(a,b)]+[v-u for v,u in zip(b,center)])]
        if not all(map(isfinite,z)):raise ValueError('nonfinite')
        f.append(z)
    return prev,f
