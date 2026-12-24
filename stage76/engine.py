"""PDF bytes to review candidates. No reference documents needed."""
import argparse
from pathlib import Path
import json
from time import perf_counter_ns as clock
import torch
from stage74.engine import compare as base
from stage75.engine import setup, export as old_export
from stage75.policy import apply, score
from .policy import revise
from .reader import Pool
from .region import scan


def compare(pdf,models,pool):
    r=base(pdf,models[0])
    t=clock()
    r['regions']=scan(pdf,r,pool)
    r['label_ms']=(clock()-t)/1e6
    t=clock()
    r['old']=r.pop('new')
    r['risk']=score(r,models[1])
    r['fast_only']=apply(r)
    r['new']=revise(r)
    r['rank_ms']=(clock()-t)/1e6
    r['backend']=pool.backend
    return r


def export(pdf,r):
    result=old_export(pdf,dict(r,old=r['fast_only']))
    result['backend']=r['backend']
    result['baseline']='75 policy on current readings'
    return result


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
