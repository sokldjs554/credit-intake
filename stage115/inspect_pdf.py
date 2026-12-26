"""PDF-only inspection and optional reproduction of the 14-page failure."""
from functools import partial
from pathlib import Path
import argparse
import json
import sys

from stage105.policy import evidence
from stage110.inspect_pdf import replay
from .model import load as boundary
from .run import infer


def inspect(pdf,root,notice=None,*,with_trace=False):
    import fitz
    import torch
    from stage86c.engine import setup,runtime,Pool
    from stage105.engine import compare
    from stage95.fast import FastOCR
    from stage95.risk import load as prior
    from stage100.ranker import load
    torch.set_num_threads(1)
    fitz.set_messages(stream=sys.stderr)
    text=[]
    with Pool() as pool,FastOCR() as fast:
        row=fast.run(partial(compare,observe=text.extend),pdf,setup(root),pool,runtime(),notice)
    row.update(packet=1,group='single',evidence=[evidence(a,b) for a,b in zip(text,text[1:])])
    if len(text)!=len(row['safe'])+1:
        raise ValueError('page count')
    items=infer([row],(boundary(),load(),prior()),True)['rows'] if row['safe'] else []
    if with_trace:
        return row,items
    return dict(mode='candidate_single',automatic_registration=False,pages=len(text),
                capacity=len(items)//5,baseline_review=sum(x['before_flag'] for x in items),
                review=sum(x['flag'] for x in items),overflow=sum(x['overflow'] for x in items),
                boundaries=items)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',nargs='?',type=Path)
    parser.add_argument('--notice',type=Path)
    parser.add_argument('--root',type=Path,default=Path('local'))
    parser.add_argument('--replay-jpeg',type=Path,metavar='CACHE')
    parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args()
    if a.replay_jpeg and not (a.pdf or a.notice):
        doc,notice=replay(a.replay_jpeg)
    elif a.pdf and not a.replay_jpeg:
        if any(f and f.stat().st_size>25*1024**2 for f in (a.pdf,a.notice)):
            parser.error('max 25 MiB per file')
        doc,notice=a.pdf.read_bytes(),a.notice.read_bytes() if a.notice else None
    else:
        parser.error('provide either a PDF or --replay-jpeg CACHE')
    result=inspect(doc,a.root,notice)
    with a.output.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
    print('pages',result['pages'],'alerts',result['review'],'overflow',result['overflow'])
