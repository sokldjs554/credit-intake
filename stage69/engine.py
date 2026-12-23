"""Add an independent geometry pass to the frozen comparison."""
from pathlib import Path
import json
from time import perf_counter_ns as clock
import torch
from stage68b.engine import compare as previous,load as base,report
from .features import pages,geometry
from .policy import decide

MODEL=Path(__file__).resolve().parents[1]/'records/69/model.json'

def load(root):
    return base(root),json.loads(MODEL.read_bytes())

def compare(pdf,bundle):
    models,head=bundle
    t=clock()
    r=previous(pdf,models)
    t1=clock()
    r['features']=geometry(pages(pdf))
    r['layout']=decide(r,head)
    t2=clock()
    r.update(before_ms=(t1-t)/1e6,added_ms=(t2-t1)/1e6)
    return r

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    args=ap.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize file')
    record=compare(args.pdf.read_bytes(),load(args.root))
    print(json.dumps({k:report(dict(outputs=record[k],ocr=record['ocr']))
                      for k in ('previous','candidate','layout')},ensure_ascii=False,indent=2))
