"""A single PDF pass, retaining a paired baseline before the two new heads."""
import argparse
from pathlib import Path
import json
from time import perf_counter_ns as clock
import torch
from stage77.engine import compare as previous,Pool,setup as prior_setup
from stage75.engine import export as old_export
from .policy import probabilities,revise,load
from .header import scan


def setup(root):
    return prior_setup(root),load()


def compare(pdf,models,pool):
    prior,model=models
    start=clock()
    r=previous(pdf,prior,pool)
    t=clock()
    r['prior77']=r.pop('new')
    r['ink']=scan(pdf)
    r['heads']=probabilities(r,model)
    r['new']=revise(r,model['params'])
    end=clock()
    r['elapsed_ms']={'77':(t-start)/1e6,'78':(end-start)/1e6}
    r['heads_ms']=(end-t)/1e6
    return r


def export(pdf,r):
    result=old_export(pdf,dict(r,old=r['prior77']))
    return dict(result,backend=r['backend'],context=r['context'],baseline='77',
                heads=r['heads'],elapsed_ms=r['elapsed_ms'])


if __name__=='__main__':
    import sys,fitz
    fitz.set_messages(stream=sys.stderr)
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    args=ap.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize PDF')
    pdf=args.pdf.read_bytes()
    with Pool() as pool:
        print(json.dumps(export(pdf,compare(pdf,setup(args.root),pool)),indent=2))
