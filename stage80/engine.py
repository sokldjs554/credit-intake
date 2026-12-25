"""Standalone inference. No full reread, reference result, or answers needed."""
import argparse,json
from pathlib import Path
from time import perf_counter_ns as tick
import torch
from stage71.engine import compare as base
from stage71b.policy import signals,refine
from stage71c.policy import signals as scope,refine as finalize
from stage72.policy import evidence,decide
from stage72b.policy import markers,refine as resolve
from stage73.policy import features,propose
from stage74.policy import adjust, routes, cues, proof_hint
from .reader import scan,headers,Pool

def prefix(pdf,bundle,pool):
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
    reads,r['calls']=scan(pdf,r["routes"],pool)
    r['recovery_ms']=(tick()-t)/1e6
    r['evidence']=evidence(texts,reads)
    r['a72']=decide(r)
    r['markers']=markers(texts)
    r['selected']=resolve(r)
    r['legacy']=propose(r,r['selected'])
    r['signals74']=[cues(t,v) for t,v in zip(texts,reads,strict=True)]
    r['new']=adjust(r)
    r["relation"]=relations(texts)
    return r

from stage75.policy import apply,score
from stage76.region import scan as regions
from stage76.policy import revise as labels
from stage77.context import scan as context
from stage77.policy import revise as contextualize
from stage78.policy import probabilities,revise as head
from stage79.policy import scores,revise as window
from stage79b.policy import refine as confirm
from stage79b.engine import setup
from .policy import relations,revise

def compare(pdf,models,pool):
    ((bundle,risk),m78),m79=models
    r=prefix(pdf,bundle,pool)
    r['regions']=regions(pdf,r,pool)
    r['old']=r.pop('new')
    r['risk']=score(r,risk)
    r['fast_only']=apply(r)
    r['baseline']=labels(r)
    r['context']=context(pdf,r)
    r['prior77']=contextualize(r)
    r['ink'],r['visual']=headers(pdf,pool)
    r['heads']=probabilities(r,m78)
    r['prior78']=head(r,m78['params'])
    r['window']=scores(r,m79)
    r['first79']=window(r,m79['params'])
    r['prior80']=confirm(r)
    r['new']=revise(r)
    r['backend']=pool.backend
    return r

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    args=ap.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize PDF')
    with Pool() as pool:
        r=compare(args.pdf.read_bytes(),setup(args.root),pool)
        print(json.dumps(dict(relation=r['relation'],prior=r['prior80'],proposals=r['new']),indent=2))
