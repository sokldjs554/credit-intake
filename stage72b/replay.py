"""Repeat selected development cases from verified PDF bytes, including all image steps."""
import argparse
from pathlib import Path
import torch
from stage59.data import packet
from stage67.bench import variant
from stage71c.plan import jobs as early
from stage72.plan import jobs as later
from audit72b import regress
from .engine import compare,setup

def run(root):
    torch.set_num_threads(1)
    bundle=setup(root)
    for tag,folder,jobs,cases in [
        ('d','71c',early,{1:{'original','jpeg','low','skew','reordered'},10:{'skew'}}),
        ('a','72',later,{1:{'skew'},6:{'original','skew'}})]:
        for (v,i,s,g),saved in zip(jobs(),regress(tag),strict=True):
            if v not in cases.get(i,set()):
                continue
            trial=compare(variant(packet(s,g,root/folder),v),bundle)
            for key in ('prev','a72','new','evidence','markers'):
                if trial[key]!=saved[key]:
                    raise ValueError((folder,i,v,key))
            print(folder,i,v,'OK',*[ [p['split'] for p in trial[k]] for k in ('prev','new')],flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path('local'))
    run(ap.parse_args().root)
