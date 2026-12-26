"""Re-run the stack from traces, verify order and recompute statistics and VLM controls."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import torch
from stage110.audit import SPECS, paths, R as BASE, read
from stage115 import audit as first
from stage115.run import predict
from stage115.score_vision import score
from stage115 import plan as previous
from . import audit,plan


def decisions(f):
    return [{k:v for k,v in x.items() if k!='extra_ms'} for x in read(f)]


def main():
    torch.set_num_threads(1)
    for spec in (previous,plan):
        if score(spec)!=json.loads((spec.R/'vlm.json').read_text()):
            raise ValueError('VLM result mismatch')
    with TemporaryDirectory() as temp:
        for k,root in ([(k,previous.R) for k in SPECS]+[('new',previous.R),('new',plan.R)]):
            source=root/k
            temp_file=Path(temp)/f'{root.name}-{k}.jsonl'
            trace=source/'trace.jsonl' if k=='new' else paths(k,BASE/k)[0]
            predict(trace,temp_file,k=='new')
            if decisions(source/'inference.jsonl')!=decisions(temp_file):
                raise ValueError('replay mismatch '+k)
            if root==previous.R:
                first.report(k,source)
    for name in ('dev94','dev100','dev105','external','trial','new'):
        audit.report(name,plan.R/name)


if __name__=='__main__':
    main()
