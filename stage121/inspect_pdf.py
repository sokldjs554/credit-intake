"""Run the CPU boundary proposal; Qwen is an independent experiment."""
import argparse,json
from pathlib import Path
from stage119.model import load,predict as cnn
from stage119.anchors import extract
from stage119.baseline import single
from stage120.vit import load as load_vit,predict as transformer
from stage120.plan import R as checkpoints
from stage115.inspect_pdf import inspect as baseline
from stage76.reader import Reader
from .layout import page_features
from .notice import cover
from .signals import inputs
from .policy import predict,assess
from . import plan


def inspect(pdf,root,mobile,deit,notice=None):
    trace,_=baseline(pdf,root,notice,with_trace=True)
    if not trace['safe']:return []
    scores=cnn(load(mobile),pdf)
    for v,h in zip(scores,extract(pdf),strict=True):v.update(h)
    vit=transformer(load_vit(deit,checkpoints/'vit.pt'),pdf)
    reader=Reader()
    try:announcement=cover(pdf,reader)
    finally:reader.close()
    rows,z=inputs(scores,trace,single(trace),vit,page_features(pdf),announcement)
    for r,a in zip(rows,z,strict=True):r['p121']=predict(a)
    cfg=json.loads((plan.R/'threshold.json').read_bytes())
    return assess(rows,**cfg)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--pdf',type=Path)
    g.add_argument('--example',type=int,choices=range(1,8))
    p.add_argument('--cache',type=Path,default=Path('local/cache/121'))
    p.add_argument('--root',type=Path,default=Path('local'))
    p.add_argument('--weight',type=Path,default=Path('local/mobile.pt'))
    p.add_argument('--deit',type=Path,default=Path('local/deit.pt'))
    p.add_argument('--output',type=Path,required=True)
    opts=p.parse_args()
    if opts.output.exists():p.error('choose new output')
    opts.output.parent.mkdir(parents=True,exist_ok=True)
    if opts.example:
        from stage81.bench import inputs as render
        from stage82.download import ensure
        s=plan.spec()
        group=s['packets'][opts.example-1]
        for k in {s['docs'][x]['source'] for x in group}:ensure(opts.cache,k,s['sources'][k])
        pdf,aux=render(s,group,opts.cache,'original')
    else:
        if opts.pdf.stat().st_size>25*1024**2:p.error('maximum size 25 MiB')
        pdf,aux=opts.pdf.read_bytes(),None
    rows=inspect(pdf,opts.root,opts.weight,opts.deit,aux)
    result=dict(boundaries=rows,automatic_registration=False,capacity=len(rows)//5,
        alerts=sum(r['alert121'] for r in rows),waiting=sum(r['waiting121'] for r in rows))
    with opts.output.open('x') as f:json.dump(result,f,indent=2)
    print(opts.output,result['alerts'],result['waiting'])
