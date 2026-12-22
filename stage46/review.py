"""Local read-only proposal for a trusted PDF of 1–20 pages; never exports originals."""
from pathlib import Path
import argparse
import json
import sys

import torch
from tools.demo_split import make_pdf
from tools.field_trial import render
from .corpus import references
from .diagnose import session
from .propose import Index,propose_pdf

def review(args):
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('25 MiB limit')
    images=render(args.pdf.read_bytes())
    if len(images)==1:
        return dict(proposed_ranges=[[1,1]],status='review',registration=False)
    index=Index(args.model,references(args.c22,args.c25))
    return propose_pdf(make_pdf(images),session(args.model),index)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path)
    for arg in ('model','c22','c25'):
        parser.add_argument('--'+arg,required=True,type=Path)
    torch.set_num_threads(1)
    print(json.dumps(review(parser.parse_args()),indent=2))
