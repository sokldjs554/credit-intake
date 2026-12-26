"""Re-evaluate old and new packets. Keep the visual evidence independent of OCR."""
import json,sys
from pathlib import Path
from time import perf_counter
import torch
from stage110.audit import SPECS
from stage115 import plan as earlier
from stage81.bench import inputs
from .visual import load,pages,predict
from . import plan

SETS={'new':(plan,116),'trial':(earlier,115),'external':(SPECS['external'],110),
      'dev94':(SPECS['dev94'],95),'dev105':(SPECS['dev105'],105),'dev100':(SPECS['dev100'],100)}


def visual(spec,cache,dest):
    torch.set_num_threads(1)
    net=load()
    with dest.open('x') as f:
        for v,i,s,g in spec.jobs():
            pdf,_=inputs(s,g,cache,v)
            start=perf_counter()
            outputs=predict(net,pages(pdf))
            print(json.dumps(dict(group=v,packet=i,outputs=outputs,
                                  ms=round(1000*(perf_counter()-start),4))),file=f,flush=True)


if __name__=='__main__':
    name=sys.argv[1]
    base,out=map(Path,sys.argv[2:4])
    spec,k=SETS[name]
    folder=base/('k'+str(k))/'src'
    out.mkdir(parents=True,exist_ok=True)
    if name=='new':
        from stage105.run import collect
        from stage115.run import predict as old
        collect(plan,Path(sys.argv[4]),folder,out/'trace.jsonl')
        old(out/'trace.jsonl',out/'inference.jsonl',True)
    visual(spec,folder,out/'visual.jsonl')
