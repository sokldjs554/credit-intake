"""Reconstruct the protected queue, including true priority before any changes."""
from pathlib import Path
from functools import lru_cache
import sys,json


@lru_cache(maxsize=1)
def models():
    import torch
    from stage95.risk import load as legacy
    from stage100.ranker import load
    from stage115.model import load as net
    torch.set_num_threads(1)
    return net(),load(),legacy()


def single(row):
    from stage100.policy import route
    from stage105.policy import policy
    from stage110.policy import schedule
    from stage110.inspect_pdf import preserve_single
    from stage115.model import score
    from stage115.policy import apply
    if not row['safe']:return []
    net,ranker,risk=models()
    batch=[row]
    old=preserve_single(schedule(batch,policy(route(batch,ranker,risk),batch)))
    signals={(row['packet'],j):p for j,p in enumerate(score(net,row),2)}
    return [dict(x,old_priority=y['priority'],mandatory=y['mandatory']) for x,y in
            zip(apply(batch,old,signals),old,strict=True)]


def save(trace,dest):
    with trace.open() as f,dest.open('x') as fp:
        for line in f:
            row=json.loads(line)
            print(json.dumps(dict(group=row['group'],mode='single',rows=single(row))),file=fp)


if __name__=='__main__':
    save(*map(Path,sys.argv[1:]))
