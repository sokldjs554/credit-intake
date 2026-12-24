"""CPU entry point for a PDF. Labels and evaluation metadata are not loaded."""
import json,argparse
from pathlib import Path
from hashlib import sha256
from time import perf_counter_ns as clock
import torch
from stage74.engine import compare as prior,setup as base_setup
from .risk import load
from .region import scan
from .policy import apply,score

def setup(root):
    return base_setup(root),load()

def compare(pdf,bundle):
    base,model=bundle
    r=prior(pdf,base)
    t=clock()
    r['regions']=scan(pdf,r)
    r['label_ms']=(clock()-t)/1e6
    t=clock()
    r['old']=r.pop('new')
    r['risk']=score(r,model)
    r['new']=apply(r)
    r['rank_ms']=(clock()-t)/1e6
    return r

def export(pdf,r):
    from stage65.infer import report
    result={k:report(dict(outputs=r[k],ocr=r['ocr'])) for k in ('old','new')}
    # The blind comparison tool calls the protected baseline 'guard'.
    return dict(pdf=sha256(pdf).hexdigest(),risk=r['risk'],regions=r['regions'],
                guard=result['old'],**result)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    args=ap.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize PDF')
    pdf=args.pdf.read_bytes()
    r=compare(pdf,setup(args.root))
    print(json.dumps(export(pdf,r),indent=2,ensure_ascii=False))
