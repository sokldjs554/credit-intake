from copy import deepcopy
from itertools import groupby
import json
from pathlib import Path

import pytest
import torch
from stage95 import fast
from stage95.plan import spec, jobs, R
from stage95.score import materialize, score, intervals, summary
from stage95.risk import load, probabilities
from stage95.policy import rank, action
from stage95.vlm import select, rerank, pair

def sample():
    with (R.parent/'86c/output.jsonl').open() as f:
        return [r for r in map(json.loads,f) if r['group']=='original']

def test_issuer_and_group_counts():
    s=spec()
    assert len(set(s['issuers']))==12
    assert len(s['docs'])==44 and sum(x['pages']for x in s['docs'].values())==74
    assert len(list(jobs()))==58
    pix=[p for v in s['docs'].values() for p in v['pixels']]
    assert len(set(pix))==len(pix)
    assert all(v['max_prior']<.94 for v in s['docs'].values())

def test_risk_ignores_metadata():
    a=sample()[0];m=load()
    assert probabilities(a,m)==probabilities(dict(a,packet=999,group='x',issuer='y',truth=[1]),m)
    a['z'][0]=float('nan')
    with pytest.raises(ValueError):probabilities(a,m)

def test_queue_cap_and_abstention():
    a=sample()
    rows=rank(a,load())
    assert sum(x['shortlist'] for x in rows)==3
    assert all(x['blocked']for x in rows if x['shortlist'])
    assert all(not x['automatic_registration'] for x in rows)
    assert [x['split']for x in rows]==[x['baseline']for x in rows]

def test_reject_duplicate_packets():
    a=sample()[0]
    with pytest.raises(ValueError):rank([a,a],load())

def test_recovered_sparse_page_requires_corroboration():
    with (R.parent/'88/live/86b.jsonl').open() as f:
        a=next(x for x in map(json.loads,f) if x['group']=='low' and x['packet']==4)
    assert a['safe'][3]['split']==1 and action(a,3)==0
    for key in ['title','front','signed','legal','number','heading']:
        b=deepcopy(a);b['h'][3][key]=True
        assert action(b,3)==1
    a['window'][3]['context']=.7
    assert action(a,3)==1

def test_vlm_may_not_overwrite_boundary_or_add_calls():
    rows=[dict(packet=i,rank=i,right=2,split=1,score=p)for i,p in enumerate([.39,.28,.01],1)]
    before=deepcopy(rows)
    assert select(rows)=={1:2,2:2}
    votes={1:dict(answer='START',right=2),2:dict(answer='CONTINUE',right=2)}
    assert rerank(rows,votes)[0]['packet']==2 and rows==before
    with pytest.raises(ValueError):rerank(rows,{})
    votes[1]['right']=3
    with pytest.raises(ValueError):rerank(rows,votes)

def test_cache_reset_even_on_error():
    from threading import Lock
    ctx=fast.FastOCR.__new__(fast.FastOCR)
    ctx.lock=Lock()
    def fail():
        fast.active.get().frames[(5,1)]=b'data'
        raise ValueError('abort')
    with pytest.raises(ValueError):ctx.run(fail)
    assert fast.active.get() is None and ctx.frames=={}
    assert ctx.run(dict)==dict(cache=dict(raster_hits=0,pooled_calls=0))

def test_pdf_limits():
    import fitz
    with fitz.open() as doc:
        doc.new_page();doc.new_page()
        pdf=doc.tobytes()
    assert len(pair(pdf,2))==2
    with pytest.raises(ValueError):pair(pdf,1)
    with pytest.raises(ValueError):pair(pdf,3)

def test_guard_saved_rows():
    with (R/'paired.jsonl').open() as f:a=json.loads(next(f))
    tasks=list(next(groupby(jobs(),key=lambda x:x[0]))[1])
    rows,docs=materialize(a,tasks)
    assert len(rows)==62 and len(docs)==44
    for field,value in [('automatic_registration',True),('score',float('nan')),('right',99),('rank',999)]:
        b=deepcopy(a)
        b['rows'][0][field]=value
        with pytest.raises((ValueError,KeyError)):materialize(b,tasks)

def test_whole_evaluation():
    report,rows,docs=score(R/'paired.jsonl')
    assert report['all']['n']==299
    assert report['all']['docs']==218
    assert sum(x['shortlist']for x in rows)==58
    for r in rows:
        assert not r['automatic_registration']
        assert not r['silent'] or r['outside']
    for k in ('was','err','outside','lost','fixed'):
        assert sum(g[k] for g in report['by_issuer'].values())==report['all'][k]
