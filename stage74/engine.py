"""Standalone inference. No full reread, reference result, or answers needed."""
import argparse,json
from pathlib import Path
from time import perf_counter_ns as tick
import torch
from stage71.engine import compare as base,setup
from stage71b.policy import signals,refine
from stage71c.policy import signals as scope,refine as finalize
from stage72.policy import evidence,decide
from stage72b.policy import markers,refine as resolve
from stage73.policy import features,propose
from .policy import adjust, routes, cues, proof_hint
from .reader import scan

def compare(pdf,bundle):
    texts=[]
    r=base(pdf,bundle,observe=texts.extend)
    r['first71']=r.pop('new')
    r['link']=signals(texts)
    r['second71']=refine(r)
    r['scope']=scope(texts)
    r['prev']=finalize(r)
    r['topics']=features(texts)
    r['proof_hint']=[proof_hint(t) for t in texts]
    r['routes']=routes(r)
    t=tick()
    reads,r['calls']=scan(pdf,r['routes'])
    r['recovery_ms']=(tick()-t)/1e6
    r['evidence']=evidence(texts,reads)
    r['a72']=decide(r)
    r['markers']=markers(texts)
    r['selected']=resolve(r)
    r['legacy']=propose(r,r['selected'])
    r['signals74']=[cues(t,v) for t,v in zip(texts,reads,strict=True)]
    r['new']=adjust(r)
    return r

if __name__=='__main__':
    from stage65.infer import report
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    a=ap.parse_args()
    torch.set_num_threads(1)
    if a.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize PDF')
    pdf=a.pdf.read_bytes()
    r=compare(pdf,setup(a.root))
    from hashlib import sha256
    print(json.dumps(dict(pdf=sha256(pdf).hexdigest(),signals=r['signals74'],routes=r['routes'],calls=r['calls'],
        **{k:report(dict(outputs=r[k],ocr=r['ocr'])) for k in ('guard','selected','new')}),indent=2))
