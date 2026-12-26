"""PDF-only inspection and optional reproduction of the 14-page failure."""
from functools import partial
from pathlib import Path
import argparse
import json
import sys

from stage105.policy import policy,evidence
from .policy import schedule


def preserve_single(items):
    """Show the proposed queue for inspection but never suppress an incumbent alert."""
    return [dict(x,experimental_flag=x['flag'],flag=x['old_flag'] or x['flag'],
                 overflow=(x['old_flag'] or x['flag']) and not x['priority'],
                 removed=False) for x in items]


def inspect(pdf,root,notice=None):
    import fitz
    import torch
    from stage86c.engine import setup,runtime,Pool
    from stage105.engine import compare
    from stage95.fast import FastOCR
    from stage95.risk import load as prior
    from stage100.ranker import load
    from stage100.policy import route
    torch.set_num_threads(1)
    fitz.set_messages(stream=sys.stderr)
    text=[]
    with Pool() as pool,FastOCR() as fast:
        row=fast.run(partial(compare,observe=text.extend),pdf,setup(root),pool,runtime(),notice)
    row.update(packet=1,group='single',evidence=[evidence(a,b) for a,b in zip(text,text[1:])])
    if len(text)!=len(row['safe'])+1:
        raise ValueError('page count')
    old=policy(route([row],load(),prior()),[row]) if row['safe'] else []
    items=schedule([row],old)
    for i,x in enumerate(items):
        x.update(prior78=row['prior78'][i]['split'],start=row['safe'][i]['start'],
                 trigger=row['safe'][i]['reason'],sparse=row['signs'][i+1]['sparse'])
    items=preserve_single(items)
    return dict(mode='protected_single',automatic_registration=False,pages=len(text),
                capacity=len(items)//5,baseline_review=sum(x['old_flag'] for x in items),
                experimental_review=sum(x['experimental_flag'] for x in items),
                review=sum(x['flag'] for x in items),overflow=sum(x['overflow'] for x in items),
                boundaries=items)


def replay(cache):
    from stage105 import plan
    from stage81.bench import inputs
    from stage82.download import ensure
    for v,i,s,g in plan.jobs():
        if v=='jpeg' and i==3:
            for k in {s['docs'][x]['source'] for x in g}:
                ensure(cache,k,s['sources'][k])
            return inputs(s,g,cache,v)
    raise ValueError('missing case')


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
