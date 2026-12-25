"""PDF bytes to review candidates. No reference documents needed."""
import argparse
from pathlib import Path
import json
from time import perf_counter_ns as clock
import torch
from stage76.engine import compare as base,setup,Pool
from stage75.engine import export as old_export
from .policy import revise
from .context import scan


def compare(pdf,models,pool):
    r=base(pdf,models,pool)
    t=clock()
    r['baseline']=r.pop('new')
    r['context']=scan(pdf,r)
    r['new']=revise(r)
    r['context_ms']=(clock()-t)/1e6
    return r


def export(pdf,r):
    result=old_export(pdf,dict(r,old=r['baseline']))
    return dict(result,backend=r['backend'],context=r['context'],baseline='76')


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
