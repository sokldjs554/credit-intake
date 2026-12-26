from pathlib import Path
from time import perf_counter
from stage120b import plan
from stage119.run import collect,base,visual
from stage81.bench import inputs
from . import vit
import sys,json


def run(folder,root,dest,mobile,deit):
    dest.mkdir(exist_ok=True,parents=True)
    collect(plan,root,folder,dest/'trace.jsonl')
    base(dest/'trace.jsonl',dest/'legacy.jsonl')
    visual(plan,folder,dest/'visual.jsonl',mobile)
    models=vit.load(deit,vit.R/'vit.pt')
    with (dest/'vit.jsonl').open('x') as f:
        for v,i,s,g in plan.jobs():
            pdf,_=inputs(s,g,folder,v)
            t=perf_counter()
            a=vit.predict(models,pdf)
            print(json.dumps(dict(group=v,packet=i,scores=a,ms=round(1000*(perf_counter()-t),3))),file=f,flush=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
