"""Fitted label bias diagnostic. Not used to change any prediction."""
import math
import csv
import json
from pathlib import Path
from collections import Counter
from .plan import R

def read(path):
    return list(map(json.loads,path.read_text().splitlines()))

def index(rows):
    d={(r['packet'],r['right']):r for r in rows}
    if len(d)!=len(rows):
        raise ValueError('duplicate pair')
    return d

def score(row):
    if row.get('finite') is not True:
        return None
    top=dict(row['first'])
    a,b=top.get('Yes'),top.get('No')
    if not a or not b or not (0<a<=1 and 0<b<=1 and a+b<=1.00001):
        return None
    return a/(a+b)

def fit(data,labels):
    pos=[score(v) for k,v in data.items() if labels[k]]
    neg=[score(v) for k,v in data.items() if not labels[k]]
    if not pos or not neg or None in pos+neg or max(neg)>=min(pos):
        raise ValueError('no separating interval')
    return (min(pos)+max(neg))/2

def vote(q,threshold):
    if q is None or not math.isfinite(q) or abs(q-threshold)<=.01:
        return 'UNKNOWN'
    return 'START' if q>threshold else 'CONTINUE'

def reference(path):
    with path.open(encoding='utf-8-sig') as f:
        return {(int(x['packet']),int(x['right'])):int(x['truth'])
                for x in csv.DictReader(f) if x['condition']=='original'}

def measure(rows,labels):
    counts=Counter(correct=0,wrong=0,hold=0)
    for k,y in rows.items():
        if y not in ('START','CONTINUE','UNKNOWN'):
            raise ValueError('answer')
        counts['hold' if y=='UNKNOWN' else 'correct' if (y=='START')==labels[k] else 'wrong']+=1
    return dict(counts,answers=dict(Counter(rows.values())))

def report():
    labels=reference(R.parent/'96/boundaries.csv')
    dev=index(read(R/'vision.jsonl'))
    old=index([r for r in read(R.parent/'97/paired.jsonl') if r['view']=='full'])
    context=index(read(R/'context.jsonl'))
    if len(dev)!=9 or set(dev)!=set(old) or set(dev)!=set(context):
        raise ValueError('development set')
    if not all(x['pixels']==old[k]['pixels']==context[k]['pixels'] for k,x in dev.items()):
        raise ValueError('different images')
    threshold=fit(dev,labels)
    external=index(read(R/'blind-vlm.jsonl'))
    test=reference(R/'external/boundaries.csv')
    expected={(p,j) for p in {i for i,_ in test} for j in (2,max(r for i,r in test if i==p))}
    if set(external)!=expected:
        raise ValueError('external set')
    def metric(rows,y):
        return {'binary':measure({k:v['answer'] for k,v in rows.items()},y),
                'adjusted':measure({k:vote(score(v),threshold) for k,v in rows.items()},y)}
    return dict(threshold=threshold,dev=dict(old=measure({k:v['answer'] for k,v in old.items()},labels),
                  context=measure({k:v['answer'] for k,v in context.items()},labels),**metric(dev,labels)),
                external=metric(external,test))

if __name__=='__main__':
    print(json.dumps(report(),indent=2))
