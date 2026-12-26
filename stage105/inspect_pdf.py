"""Read a single local PDF. Reviewed recommendations only, no registration."""
import argparse
import json
from functools import partial
from pathlib import Path
import sys

from .policy import evidence,policy


def inspect(pdf,root,notice=None):
    import fitz
    import torch
    from stage86c.engine import setup,runtime,Pool
    from .engine import compare
    from stage95.fast import FastOCR
    from stage95.risk import load as prior
    from stage100.ranker import load
    from stage100.policy import route
    torch.set_num_threads(1)
    fitz.set_messages(stream=sys.stderr)
    text=[]
    with Pool() as pool,FastOCR() as fast:
        data=fast.run(partial(compare,observe=text.extend),pdf,setup(root),pool,runtime(),notice)
    data.update(packet=1,group='single',evidence=[evidence(a,b) for a,b in zip(text,text[1:])])
    if len(text)!=len(data['safe'])+1:
        raise ValueError('page count')
    rows=policy(route([data],load(),prior()),[data]) if data['safe'] else []
    return dict(mode='shadow',automatic_registration=False,pages=len(text),
                baseline_review=sum(x['old_review'] for x in rows),
                suggested_review=sum(x['review'] for x in rows),boundaries=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path)
    parser.add_argument('--notice',type=Path)
    parser.add_argument('--root',type=Path,default=Path('local'))
    args=parser.parse_args()
    if any(f and f.stat().st_size>25*1024**2 for f in (args.pdf,args.notice)):
        parser.error('max 25 MiB per file')
    output=inspect(args.pdf.read_bytes(),args.root,args.notice.read_bytes() if args.notice else None)
    print(json.dumps(output,ensure_ascii=False,indent=2))
