"""Materialize visual evidence from the historical public forms only."""
from importlib import import_module
from pathlib import Path
import json,sys

TRAIN=('71','71b','71c','72','72b','73','74','75')
DEV=('76','77','78')

def history(tags):
    for tag in tags:
        plan=import_module('stage'+tag+'.plan')
        for (v,i,s,g),line in zip(plan.jobs(),(plan.R/'output.jsonl').read_bytes().splitlines(),strict=True):
            if v=='repeat':
                continue
            r=json.loads(line)
            if (v,i)!=(r['group'],r['packet']):
                raise ValueError('packet mismatch')
            yield tag,v,i,s,g,r

def extract(root,out):
    from stage59.data import packet
    from stage67.bench import variant
    from .vision import scan
    cache={}
    with out.open('x') as f:
        for tag,v,i,s,g,r in history(TRAIN+DEV):
            key=tag,i
            if v=='original':
                cache[key]=packet(s,g,root/tag)
            if v=='reordered':
                raw=packet(s,g,root/tag)
            else:
                raw=cache[key]
            ink=scan(variant(raw,v))
            if len(ink)!=len(r['z'])+1:
                raise ValueError('page mismatch')
            print(json.dumps([tag,v,i,ink],separators=(',',':')),file=f,flush=True)
            if i==1:
                print(tag,v,flush=True)

if __name__=='__main__':
    extract(*map(Path,sys.argv[1:]))
