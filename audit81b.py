"""Independent re-evaluation and optional alternative label for the budget sheet."""
import sys
from pathlib import Path
from collections import defaultdict
from audit81 import audit,check_signal,rows,table
from stage81.plan import R as first,jobs as devjobs
from stage81b.plan import R,jobs
from stage81b.policy import revise

def validate(r):
    check_signal(dict(r,new=r['stage81']))
    from stage81.policy import revise as first_policy
    if r['bare']!=first_policy(r,listed=False) or revise(r)!=r['new']:
        raise ValueError('decision drift')
    for x,y in zip(r['new'],r['stage81'],strict=True):
        if (y['review'] or x['split']!=y['split']) and (not x['review'] or x['decision'] is not None):
            raise ValueError('unsafe change')
    r['bare']=revise(r,listed=False)

def process(data,expected,dev=False):
    t=defaultdict(list)
    batch=defaultdict(list)
    for r,(v,i,s,g) in zip(data,expected,strict=True):
        if (r['group'],r['packet'])!=(v,i):
            raise ValueError('misaligned reference')
        if dev and v=='repeat':
            continue
        if 'stage81' in r:
            validate(r)
        elif not dev or i in (4,5,8):
            raise ValueError('missing signal')
        else:
            r['stage81']=r['new']
            r['bare']=r['new']
        if v=='repeat':
            past=batch['original'][i-1][0]
            if any(past[k]!=r[k] for k in ('prior81','stage81','new','structure81','bare','list81','z')):
                raise ValueError('repeat mismatch')
        batch[v].append((r,[s['docs'][k] for k in g]))
    methods=[('prior81','80'),('stage81','81'),('bare','81b_no_notice'),('new','81b')]
    if dev:
        methods=[methods[1],methods[-1]]
    for v,items in batch.items():
        audit(v,items,t,methods)
    for _,name in methods:
        a=[x for x in t['comparison'] if x['method']==name and x['group']!='repeat']
        t['total'].append(dict(method=name,**{k:sum(x[k] for x in a) for k in a[0] if k not in ('group','method')}))
    if not dev:
        for name in ['80','81b']:
            relevant=[x for x in t['boundaries'] if x['method']==name and x['group']!='repeat' and x['packet']==3]
            # The alternative convention removes the edge before the budget form.
            # Reordering rotates the application to the end.
            alt=sum(int(x['split']!=(0 if x['right']==(2 if x['group']=='reordered' else 3) else x['y']))-x['error'] for x in relevant)
            current=next(x['error'] for x in t['total'] if x['method']==name)
            t['sensitivity'].append(dict(method=name,separate=current,combined=current+alt))
        prior,new=t['total'][0],t['total'][-1]
        t['gate'].append(dict(protected_displaced=0,lost=new['lost'],improvement=prior['error']-new['error'],
                     eligible=new['lost']==0 and prior['error']>new['error'],automatic_registration=False))
    return t

def reports(data,regression):
    t=process(data,jobs())
    previous=rows(first/'output.jsonl')
    idx={(x['group'],x['packet']):i for i,x in enumerate(previous)}
    for r in regression:
        k=idx[r['group'],r['packet']]
        if r['stage81']!=previous[k]['new']:
            raise ValueError('development reproduction failed')
        previous[k]=r
    development=process(previous,devjobs(),True)
    for k in ('comparison','total','cases','boundaries'):
        t['dev_'+k]=development[k]
    return {k:table(v) for k,v in t.items() if v}

if __name__=='__main__':
    dest=Path(sys.argv[2])
    dest.mkdir(exist_ok=False)
    for k,v in reports(rows(Path(sys.argv[1])),rows(Path(sys.argv[3]) if len(sys.argv)>3 else R/'dev.jsonl')).items():
        (dest/(k+'.csv')).write_bytes(v.encode())
