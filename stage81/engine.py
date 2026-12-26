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
from stage80.reader import scan,headers,Pool

def prefix(pdf,bundle,pool,texts):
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
from stage80.policy import relations,revise

def original(pdf,models,pool,texts):
    ((bundle,risk),m78),m79=models
    r=prefix(pdf,bundle,pool,texts)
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

from .policy import heading,roster,revise as decide81
from .recover import recover
from stage75.engine import export
import fitz,sys

def notice_text(pdf):
    if not pdf:
        return []
    with fitz.open(stream=pdf,filetype='pdf') as src:
        if not 1<=len(src)<=32:
            raise ValueError('expected 1..32 notice pages')
        return [p.get_text(sort=True)[:25000] for p in src]

def compare(pdf,models,pool,notice=None):
    if len(pdf)>25*1024**2 or (notice and len(notice)>25*1024**2):
        raise ValueError('oversize PDF')
    t=tick()
    texts=[]
    r=original(pdf,models,pool,texts)
    mid=tick()
    r['prior81']=r.pop('new')
    r['first_title']=[heading(x) for x in texts]
    r['list81']=roster(notice_text(notice))
    r['retried']=recover(pdf,pool,r)
    r['title81']=[s or r['retried'].get(str(i),{}).get('title','') for i,s in enumerate(r['first_title'],1)]
    r['new']=decide81(r)
    end=tick()
    r['ms81']=[(mid-t)/1e6,(end-mid)/1e6]
    return r

def inspect(pdf,r):
    return dict(export(pdf,dict(r,old=r['prior81'])),title81=r['title81'],list81=r['list81'],
                baseline='80',backend=r['backend'],automatic_registration=False)

if __name__=='__main__':
    fitz.set_messages(stream=sys.stderr)
    p=argparse.ArgumentParser()
    p.add_argument('pdf',type=Path)
    p.add_argument('--notice',type=Path)
    p.add_argument('--root',type=Path,default=Path('local'))
    a=p.parse_args()
    torch.set_num_threads(1)
    with Pool() as pool:
        pdf=a.pdf.read_bytes()
        notice=a.notice.read_bytes() if a.notice else None
        print(json.dumps(inspect(pdf,compare(pdf,setup(a.root),pool,notice)),indent=2))
