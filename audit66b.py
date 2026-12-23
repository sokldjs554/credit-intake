"""Same accounting as 66A, with two new controls on second holdout."""
import sys
import json
from pathlib import Path
from audit60 import rows
from audit66 import aggregate as compute,methods as original
from stage66.policy import decide as first
from stage66.plan import R as A
from stage66b.plan import R,jobs,accept
from stage66b.policy import decide,anchored
from stage66b.review import queue


def label(r):
    return ('long_' if r['packet']>14 else '')+r['variant']


def methods(a,b,params,pol,keep):
    if a['logits']!=b['second'] or decide(b,pol)!=b['outputs']:
        raise ValueError('dual pass drift')
    base=json.loads((A/'policy.json').read_bytes())
    interim=dict(b,outputs=first(b,base))
    out=original(a,interim,params,base,keep)
    out['phase_a']=out['candidate']
    new=b['outputs']
    out.update(candidate=new,strict=anchored(b,new),
        no_review=[dict(split=e['split'],review=False) for e in new],
        matched=[dict(split=e['split'],review=(a['packet'],j) in keep) for j,e in enumerate(new)])
    return out


def aggregate(folder=R):
    return compute(folder,R=R,jobs=jobs,label=label,methods=methods,queue=queue,accept=accept)


if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else R
    results=aggregate(folder)
    if '--write' in sys.argv:
        for name,data in results.items():
            (folder/name).write_bytes(data.encode())
    print(results['summary.json'],end='')
