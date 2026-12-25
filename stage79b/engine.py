"""Retain both earlier proposals for paired checking."""
from time import perf_counter_ns as clock
from stage79.engine import Pool,setup,compare as previous,export
from .policy import refine

def compare(pdf,models,pool):
    r=previous(pdf,models,pool)
    t=clock()
    r['first79']=r.pop('new')
    r['new']=refine(r)
    r['elapsed_ms']['79b']=r['elapsed_ms']['79']+(clock()-t)/1e6
    return r

if __name__=='__main__':
    import argparse,sys,json,fitz,torch
    from pathlib import Path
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
