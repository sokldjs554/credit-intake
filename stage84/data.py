import importlib,json,math
from pathlib import Path
from stage79.policy import vector
R=Path(__file__).resolve().parents[1]/'records'
TRAIN=('79','79b','80','80b')
TUNE=('81',)
CAL=('81b','81c')
DEV=('82','82b')

def features(r,i):
    # Frozen visual encoders and continuous model evidence, no proposal or source metadata.
    d=vector(r,i)
    d.update({'score_'+k:r['window'][i][k] for k in ('single','context','restored')})
    d.update(title_p=r['heads'][i]['title'],z_bounded=math.tanh(r['z'][i]/4))
    if not all(math.isfinite(v) for v in d.values()):
        raise ValueError('nonfinite')
    return {k:float(v) for k,v in d.items()}

def examples(tags):
    seen=set()
    for tag in tags:
        mod=importlib.import_module('stage'+tag+'.plan')
        names={s.replace(' ','')for s in mod.spec()['issuers']}
        if names & seen:raise ValueError('issuer overlap')
        seen.update(names)
        with (R/tag/'output.jsonl').open() as f:
            for (v,n,s,g),r in zip(mod.jobs(),map(json.loads,f),strict=True):
                if (r['group'],r['packet'])!=(v,n):raise ValueError('alignment')
                if v=='repeat':continue
                y=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
                if len(y)!=len(r['z']):raise ValueError('length')
                yield tag,r,y
