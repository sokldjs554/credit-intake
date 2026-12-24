"""Measure both proposals with a shared OCR pass."""
import json
from pathlib import Path
import torch
from stage71.engine import compare as base,setup
from stage71b.policy import signals,refine
from stage71c.policy import signals as scope,refine as finalize

def compare(pdf,bundle):
    from time import perf_counter_ns as tick
    texts=[]
    r=base(pdf,bundle,observe=texts.extend)
    t=tick()
    r['first71']=r.pop('new')
    r['link']=signals(texts)
    r['second71']=refine(r)
    r['scope']=scope(texts)
    r['prev']=finalize(r)
    r['additional_ms']+=(tick()-t)/1e6
    from stage72.reader import scan
    from stage72.policy import evidence,decide
    t=tick()
    reads=scan(pdf) if r['ocr'] else [(0.,'native',False,'','')]*len(texts)
    r['evidence']=evidence(texts,reads)
    r['a72']=decide(r)
    r['recovery_ms']=(tick()-t)/1e6
    from .policy import markers,refine as resolve
    t=tick()
    r['markers']=markers(texts)
    r['new']=resolve(r)
    r['confirmation_ms']=(tick()-t)/1e6
    return r

if __name__=='__main__':
    import argparse
    from stage65.infer import report
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    args=ap.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize file')
    from hashlib import sha256
    pdf=args.pdf.read_bytes()
    r=compare(pdf,setup(args.root))
    result={k:report(dict(outputs=r[k],ocr=r['ocr'])) for k in ('candidate','layout','guard','first71','second71','prev','a72','new')}
    print(json.dumps(dict(result,pdf=sha256(pdf).hexdigest()),ensure_ascii=False,indent=2))
