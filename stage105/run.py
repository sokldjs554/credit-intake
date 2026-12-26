"""Replay development records or run a frozen collection. Never feed answers to policy."""
import json
import sys
from pathlib import Path
from functools import partial
from itertools import groupby
from time import perf_counter
from .policy import policy,evidence
from . import plan
from stage95 import plan as earlier
from stage100 import plan as previous

SETS={'dev94':earlier,'dev100':previous,'external':plan}


def predict(trace, out):
    from stage100.policy import route
    from stage100.ranker import load
    from stage95.risk import load as old
    models=load(),old()
    with trace.open() as inp, out.open('x') as f:
        for v,g in groupby(map(json.loads,inp),lambda x:x['group']):
            batch=list(g)
            t=perf_counter()
            old_rows=route(batch,*models)
            rank_ms=1000*(perf_counter()-t)
            t=perf_counter()
            result=policy(old_rows,batch)
            policy_ms=1000*(perf_counter()-t)
            print(json.dumps(dict(group=v,rows=result,rank_ms=rank_ms,policy_ms=policy_ms)),file=f)


def collect(spec,root,folder,out):
    import fitz,torch
    from stage81.bench import inputs
    from stage86c.engine import setup,runtime,Pool
    from .engine import compare
    from stage95.fast import FastOCR
    from stage82.download import prepare
    torch.set_num_threads(1)
    fitz.set_messages(stream=sys.stderr)
    prepare(folder,spec.spec())
    models,head=setup(root),runtime()
    with Pool() as pool, FastOCR() as fast, out.open('x') as f:
        for group,i,s,g in spec.jobs():
            pdf,notice=inputs(s,g,folder,group)
            text=[]
            start=perf_counter()
            row=fast.run(partial(compare,observe=text.extend),pdf,models,pool,head,notice)
            mid=perf_counter()
            labels=[evidence(a,b) for a,b in zip(text,text[1:])]
            end=perf_counter()
            if len(text)!=len(row['safe'])+1:
                raise ValueError('page count')
            keep="new safe prior81 prior78 window visual heads h signs z ocr p84".split()
            item={k:row[k] for k in keep}
            item.update(group=group,packet=i,ms=1000*(mid-start),evidence=labels,
                        evidence_ms=1000*(end-mid))
            print(json.dumps(item,separators=(',',':')),file=f,flush=True)
            print(group,i,round(item['ms']),flush=True)


if __name__=='__main__':
    key,root,cache,target=sys.argv[1:]
    dest=Path(target)
    dest.mkdir(parents=True,exist_ok=True)
    collect(SETS[key],Path(root),Path(cache),dest/'trace.jsonl')
    predict(dest/'trace.jsonl',dest/'decisions.jsonl')
