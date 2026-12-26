"""Keep source boundaries in input construction and out of the inference call."""
from pathlib import Path
from hashlib import sha256
import json,sys,importlib,torch
from stage81.bench import inputs
from .engine import setup,compare,Pool

def run(root,dest,stage):
    if stage not in ('81b','81c','82','82b'):
        raise ValueError('unknown group')
    from .download import prepare
    plan=importlib.import_module('stage'+stage+'.plan')
    prepare(root/stage,plan.spec())
    tasks=plan.jobs
    infer=compare
    if stage=='82b':
        from stage82b.engine import compare as infer
    torch.set_num_threads(1)
    models=setup(root)
    with Pool() as pool,dest.open('x') as f:
        for v,i,s,g in tasks():
            pdf,notice=inputs(s,g,root/stage,v)
            r=infer(pdf,models,pool,notice)
            item=dict(group=v,packet=i,input_sha=sha256(pdf).hexdigest(),
                      notice_sha=sha256(notice).hexdigest() if notice else None,**r)
            print(json.dumps(item,separators=(',',':')),file=f,flush=True)
            print(v,i,flush=True)
if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3] if len(sys.argv)>3 else '82')
