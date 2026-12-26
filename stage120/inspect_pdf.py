"""One real PDF or an original public packet, never a record lookup."""
import argparse,json,sys
from pathlib import Path
from . import plan,vit,risk
from stage119.anchors import extract
from stage119.model import load,predict
from stage119.baseline import single
from stage119.policy import route


def inspect(pdf,root,weight,deit,notice=None):
    from stage115.inspect_pdf import inspect as initial
    row,_=initial(pdf,root,notice,with_trace=True)
    signals=predict(load(weight),pdf)
    for a,b in zip(signals,extract(pdf),strict=True):a.update(b)
    prior=single(row)
    before=route(signals,row,prior)
    scores=vit.predict(vit.load(deit,plan.R/'vit.pt'),pdf)
    items=risk.review(before,scores,prior,row['h'])
    return dict(mode='research_only',pages=len(items)+1,automatic_registration=False,
                review_before=sum(x['flag'] for x in items),
                review=sum(x['flag120'] for x in items),capacity=len(items)//5,
                overflow=sum(x['overflow120'] for x in items),boundaries=items)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--pdf',type=Path)
    group.add_argument('--example',type=int,choices=range(1,13))
    p.add_argument('--challenge',action='store_true')
    p.add_argument('--cache',type=Path,default=Path('local/cache/120'))
    p.add_argument('--weight',type=Path,default=Path('local/mobile.pt'))
    p.add_argument('--deit',type=Path,default=Path('local/deit.pt'))
    p.add_argument('--root',type=Path,default=Path('local'))
    p.add_argument('--output',type=Path,required=True)
    opts=p.parse_args()
    if opts.output.exists():p.error('choose a new output file')
    if opts.example:
        from stage81.bench import inputs
        from stage82.download import ensure
        s=plan.spec()
        g=s['packets'][opts.example-1]
        for k in {s['docs'][x]['source'] for x in g}:
            ensure(opts.cache,k,s['sources'][k])
        pdf,notice=inputs(s,g,opts.cache,'original')
    else:
        if opts.pdf.stat().st_size>25*1024**2:p.error('maximum size is 25 MiB')
        pdf,notice=opts.pdf.read_bytes(),None
    out=inspect(pdf,opts.root,opts.weight,opts.deit,notice)
    if opts.challenge:
        from .challenge import guard
        out['comparison']=guard(out['boundaries'])
        out['additional_review']=sum(b['alert'] for b in out['comparison'])
        for x in out['comparison']:
            if x['veto'] or x['disagree']:
                print('guard',x['right'],'proposal',x['proposal'],'review',x['alert'])
    opts.output.parent.mkdir(parents=True,exist_ok=True)
    with opts.output.open('x') as f:json.dump(out,f,indent=2)
    for b in out['boundaries']:
        print(b['right'],b['old'],'->',b['split'],b['reason'],'review',b['flag120'])
    print('research only',opts.output)
