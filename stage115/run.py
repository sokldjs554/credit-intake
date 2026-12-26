"""Run inference independently from scoring, also preserve the single-PDF route."""
from pathlib import Path
import sys,json,torch
from time import perf_counter
from itertools import groupby
from stage95.risk import load as legacy
from stage100.ranker import load as ranker
from stage100.policy import route
from stage105.policy import policy
from stage110.policy import schedule
from stage110.inspect_pdf import preserve_single
from .model import score,load
from .policy import apply
from . import plan


def infer(batch,models,single):
    net,rank,risk=models
    proposals=schedule(batch,policy(route(batch,rank,risk),batch))
    if single:
        if len(batch)!=1:
            raise ValueError('expected one document')
        proposals=preserve_single(proposals)
    start=perf_counter()
    predictions={(r['packet'],j):p for r in batch for j,p in enumerate(score(net,r),2)}
    items=apply(batch,proposals,predictions)
    return dict(group=batch[0]['group'],mode='single' if single else 'batch',
                rows=items,extra_ms=round(1000*(perf_counter()-start),5))


def predict(src,dest,separate=False):
    torch.set_num_threads(1)
    models=load(),ranker(),legacy()
    with src.open() as f,dest.open('x') as out:
        for group,stream in groupby(map(json.loads,f),key=lambda r:r['group']):
            packets=list(stream)
            groups=([r for r in packets if r['packet']<=2],[r for r in packets if r['packet']>2]) if separate else [packets]
            for block in groups:
                if not block:
                    continue
                for batch,single in [(block,False)]+[([r],True) for r in block]:
                    print(json.dumps(infer(batch,models,single)),file=out)


def main(name,dest,cache,root=Path('local')):
    from stage110.audit import paths,R,SPECS
    dest.mkdir(parents=True,exist_ok=True)
    if name=='new':
        from stage105.run import collect
        src=dest/'trace.jsonl'
        collect(plan,root,cache,src)
    elif name in SPECS:
        src=paths(name,R/name)[0]
    else:
        raise ValueError('dataset')
    predict(src,dest/'inference.jsonl',name=='new')


if __name__=='__main__':
    main(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]) if len(sys.argv)>3 else Path('local/src115'),Path(sys.argv[4]) if len(sys.argv)>4 else Path('local'))
