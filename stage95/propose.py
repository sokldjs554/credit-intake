"""Fast PDF proposal with the retained 88 decision and review policy."""
from pathlib import Path
import argparse,json,sys,time
import fitz,torch
from stage86c.engine import Pool,setup,runtime,compare,inspect
from .fast import FastOCR

def run(path,root,notice):
    fitz.set_messages(stream=sys.stderr)
    torch.set_num_threads(1)
    if any(p and p.stat().st_size>25*1024**2 for p in (path,notice)):
        raise ValueError('oversize')
    pdf=path.read_bytes()
    extra=notice.read_bytes() if notice else None
    models,head=setup(root),runtime()
    with FastOCR() as worker,Pool() as pool:
        start=time.perf_counter()
        r=worker.run(compare,pdf,models,pool,head,extra)
        elapsed=(time.perf_counter()-start)*1000
    return dict(inspect(pdf,r),ms=elapsed,cache=r['cache'],manual_signoff_required=True,
                policy='86c',automatic_registration=False)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    ap.add_argument('--notice',type=Path)
    a=ap.parse_args()
    print(json.dumps(run(a.pdf,a.root,a.notice),ensure_ascii=False,indent=2))
