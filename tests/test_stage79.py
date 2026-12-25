from copy import deepcopy
import json
import pytest
from stage79.policy import R,revise,vector,scores,load
from stage79.budget import triage
from stage79.plan import spec
from audit79 import check,development,rows

@pytest.fixture(scope='module')
def sample():
    return rows(R/'output.jsonl')

def test_frozen():
    s=spec()
    assert len(s['issuers'])==14 and len(s['docs'])==57
    assert sum(d['pages'] for d in s['docs'].values())==85
    assert max(d['max_prior'] for d in s['docs'].values())<.94

def test_previous_misses():
    data,_=development('78')
    for v,j in [('jpeg',4),('low',3),('skew',3),('skew',4)]:
        r=next(a for a in data if a['packet']==6 and a['group']==v)
        a=r['new'][j-2]
        b=r['prior78'][j-2]
        assert not b['split'] and a['split'] and a['decision'] is None and a['review']
        if v=='jpeg':
            assert not b['review']
        if v=='skew':
            assert r['visual'][j-1]['applied']

def test_blind(sample):
    r=deepcopy(sample[1])
    expected=scores(r,load())
    r.update(group='fake',issuer='fake',packet=-1,truth=[0],new=[])
    assert expected==scores(r,load())
    a=vector(r,0)
    r['visual'][4]['geom'][1]+=3
    assert vector(r,0)==a
    r['visual'][3]['geom'][1]+=2
    assert vector(r,0)!=a

@pytest.mark.parametrize('v',['original','jpeg','reordered','low','skew'])
def test_capacity(v,sample):
    batch=[r for r in sample if r['group']==v]
    q=triage(batch)
    assert q['capacity']==14 and q['edges']==71
    assert not q['automatic_registration'] and len(q['review_now'])<=14
    assert len(q['review_now']+q['waiting'])==sum(e['review'] for r in batch for e in r['new'])
    assert all(e['decision'] is None for e in q['waiting']+q['review_now'])

def test_untrusted(sample):
    r=deepcopy(sample[0])
    r['visual'][0]['angle']=float('nan')
    with pytest.raises(ValueError):
        check(r)
    with pytest.raises(ValueError):
        triage([sample[0]]*2)

def test_rank_only(sample):
    params=load()['params']
    for r in sample:
        changes=revise(r,params,alerts=False,split=False)
        for a,b in zip(changes,r['prior78'],strict=True):
            assert dict(a,priority=b['priority'])==b

def test_deskew_pixels():
    import cv2,numpy as np,fitz
    from stage79.vision import scan
    from stage72.reader import rotate
    g=np.full((1000,800),255,np.uint8)
    for y in range(40,200,40):
        cv2.line(g,(80,y),(720,y),0,2)
    with fitz.open() as doc:
        for x in (g,rotate(g,1.5),rotate(g,-1.5)):
            p=doc.new_page(width=800,height=1000)
            p.insert_image(p.rect,stream=cv2.imencode('.png',x)[1].tobytes())
        a,b,c=scan(doc.tobytes())
    assert not a['applied'] and b['applied'] and c['applied']
    assert abs(b['angle']+1.5)<.3 and abs(c['angle']-1.5)<.3

def test_sparse_veto_keeps_review(sample):
    from stage79b.policy import refine
    targets=[]
    for r in sample:
        if r['group']=='repeat':
            continue
        for a,b in zip(r['new'],refine(dict(r,first79=r['new'])),strict=True):
            if b['reason']=='sparse_veto':
                assert a['split'] and not b['split'] and b['review'] and b['decision'] is None
                targets.append(r['group'])
    assert targets==['original','reordered','jpeg','low','skew']

def test_confirmation_is_new():
    from stage79b.plan import spec as second
    s=second()
    assert not set(s['issuers']) & set(spec()['issuers'])
    assert len(s['issuers'])==7 and len(s['docs'])==38
    assert sum(d['pages'] for d in s['docs'].values())==45
