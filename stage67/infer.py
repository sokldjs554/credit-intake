"""Local comparison only. Research predictions cannot authorize registration."""
import argparse,json
from pathlib import Path
import torch
from stage66b import infer as base
from stage65.infer import report
from .engine import backend,run
from .plan import R


def compare(pdf,root):
    torch.set_num_threads(1)
    before,ms=base.run(pdf,base.setup(root/'models65',R.parent/'66b/policy.json'))
    results={'prior':dict(**report(before),timing=ms)}
    primary,secondary=[backend(root/'models67',name) for name in ['focus','order']]
    policy=json.loads((R/'policy.json').read_bytes())
    after,cost=run(pdf,primary,secondary,policy)
    results['candidate']=dict(**report(after),timing=cost,retry_pages=after['retry_pages'],
                              second_pass=any(after['mask']))
    return dict(research_only=True,automatic_registration=False,**results)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    args=ap.parse_args()
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize PDF')
    print(json.dumps(compare(args.pdf.read_bytes(),args.root),indent=2))
