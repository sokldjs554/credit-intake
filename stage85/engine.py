"""Inference with optional matching public notice and no source metadata."""
import argparse,json,sys,fitz,torch
from time import perf_counter_ns as tick
from pathlib import Path
from stage81.engine import original,setup,Pool,heading,roster,notice_text,recover,decide81,inspect
from stage81b.policy import extract,revise
from stage81c.policy import observe,warn
from stage82.policy import observe as cues,apply
def capture(pdf,models,pool,notice=None):
    if len(pdf)>25*1024**2 or (notice and len(notice)>25*1024**2):
        raise ValueError('oversize PDF')
    t=tick()
    texts=[]
    r=original(pdf,models,pool,texts)
    mid=tick()
    r['prior81']=r.pop('new')
    r['first_title']=[heading(x) for x in texts]
    pages=notice_text(notice)
    r['list81']=roster(pages)
    r['retried']=recover(pdf,pool,r)
    r['title81']=[s or r['retried'].get(str(i),{}).get('title','') for i,s in enumerate(r['first_title'],1)]
    r['stage81']=decide81(r)
    r['bare']=decide81(r,listed=False)
    r['structure81']=extract(texts)
    r['stage81b']=revise(r)
    r['body']=observe(texts)
    r['stage81c']=warn(r)
    split=tick()
    r['evidence82']=cues(texts,pages)
    r['new']=apply(r)
    end=tick()
    r['ms81']=[(mid-t)/1e6,(split-mid)/1e6]
    r['extra82']=(end-split)/1e6
    return r,texts

from stage82b.engine import refine
from stage84.data import features,R
from stage84.train import load
from .policy import signals,process

def runtime():
    return load(),json.loads((R/'84/network.json').read_bytes())['features']

@torch.inference_mode()
def predict(r,head):
    model,names=head
    a=[]
    for i in range(len(r['new'])):
        row=features(r,i)
        if list(row)!=names:raise ValueError('feature schema')
        a.append(list(row.values()))
    return model(torch.tensor(a)).sigmoid().flatten().tolist() if a else []

def compare(pdf,models,pool,head,notice=None,*,observe=None):
    t=tick()
    r,texts=capture(pdf,models,pool,notice)
    if observe is not None:
        observe(tuple(texts))
    r=refine(pdf,r,pool)
    t1=tick()
    r['signs']=list(map(signals,texts))
    r['p84']=predict(r,head)
    r['trial']=process(r,r['p84'],r['signs'])
    r['total85_ms']=[(t1-t)/1e6,(tick()-t1)/1e6]
    return r
