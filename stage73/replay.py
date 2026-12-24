"""Reread the on-disk source PDF, keeping answers outside the prediction call."""
from pathlib import Path
import argparse,json
import torch
from stage59.data import packet
from stage67.bench import variant
from stage71c.plan import spec as early
from stage72.plan import spec as later
from stage72b.plan import spec as recent
from stage72b.engine import compare as old
from .engine import compare,setup
from .plan import R

def replay(root):
    torch.set_num_threads(1)
    models=setup(root)
    saved={(s,v,i):r for s,v,i,r in map(json.loads,(R/'dev.jsonl').read_bytes().splitlines())}
    for tag,spec,i,conditions in [('72b',recent,1,('original','jpeg','low','skew')),
                                 ('72',later,1,('skew',)),('71c',early,1,('original',)),
                                 ('71c',early,10,('skew',))]:
        s=spec()
        source=packet(s,s['packets'][i-1],root/tag)
        for v in conditions:
            pdf=variant(source,v)
            before=old(pdf,models)
            after=compare(pdf,models)
            if any(after[k]!=value for k,value in saved[tag,v,i].items()):
                raise ValueError((tag,v,i,'evidence mismatch'))
            print(tag,v,i,'72B',[e['split'] for e in before['new']],
                  '73',[e['split'] for e in after['new']],'calls',sum(after['calls']),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path('local'))
    replay(ap.parse_args().root)
