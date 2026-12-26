"""Run a single file and retain the complete review queue regardless of budget."""
from pathlib import Path
import argparse
import json
from stage115.inspect_pdf import inspect as initial
from .visual import pages,predict,load
from .policy import combine


def inspect(pdf,root,notice=None):
    base=initial(pdf,root,notice)
    scores=predict(load(),pages(pdf))
    decisions=combine(base['boundaries'],{(1,i):q for i,q in enumerate(scores,2)})
    items=list(decisions.values())
    return dict(mode='visual_single',automatic_registration=False,pages=base['pages'],
                baseline_review=base['baseline_review'],review=sum(x['flag'] for x in items),
                capacity=len(items)//5,overflow=sum(x['overflow'] for x in items),
                boundaries=items)


def main(predictor=inspect):
    p=argparse.ArgumentParser()
    p.add_argument('pdf',nargs='?',type=Path)
    p.add_argument('--notice',type=Path)
    p.add_argument('--root',type=Path,default=Path('local'))
    p.add_argument('--example',type=int,choices=(1,2,3,4,5))
    p.add_argument('--cache',type=Path,default=Path('local/k115/src'))
    p.add_argument('--output',required=True,type=Path)
    args=p.parse_args()
    if args.example and not (args.pdf or args.notice):
        from stage115 import plan
        from stage81.bench import inputs
        from stage82.download import ensure
        s=plan.spec()
        group=s['packets'][args.example-1]
        for k in {s['docs'][key]['source'] for key in group}:
            ensure(args.cache,k,s['sources'][k])
        pdf,notice=inputs(s,group,args.cache,'original')
    elif args.pdf and not args.example:
        if any(f and f.stat().st_size>25*1024**2 for f in (args.pdf,args.notice)):
            p.error('max 25 MiB per file')
        pdf=args.pdf.read_bytes()
        notice=args.notice.read_bytes() if args.notice else None
    else:
        p.error('Choose a PDF or one example')
    if args.output.exists():
        p.error('Choose a fresh output path')
    result=predictor(pdf,args.root,notice)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
    for x in result['boundaries']:
        print(x['right'],x['old'],'->',x['split'],x['reason'],'review',x['flag'])
    print('review',result['review'],'overflow',result['overflow'],'auto',False)


if __name__=='__main__':
    main()
