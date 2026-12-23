import json
import numpy as np
import pytest
import torch
from stage65.model import inputs,Sequence
from stage67.export import One
from stage67.train import permute
from stage67.plan import R,spec,jobs
from stage67.engine import signals,run
from stage67.policy import decide,reread
from stage67.calibrate import tune
from audit67 import rows,extra
from check67 import verify


def test_integrity():
    result=verify()
    assert not result['automatic_registration']
    s=spec()
    assert len(set(s['issuers']))==26
    assert sum(d['kind']=='application' and d['pages']>1 for d in s['docs'].values())==34
    assert len(list(jobs()))==185


def test_pages_move_together():
    docs=[dict(pages=2),dict(pages=1),dict(pages=3)]
    group=(docs,np.arange(6),list('abcdef'),list('ABCDEF'))
    d,x,t,u=permute(group,[2,1,0])
    assert [r['pages'] for r in d]==[3,1,2]
    assert x.tolist()==[3,4,5,2,0,1] and ''.join(t)=='defcab' and ''.join(u)=='DEFCAB'
    with pytest.raises(ValueError):
        permute(group,[0,1,1])


@pytest.mark.parametrize('n',[2,3,8,12,20])
def test_export_adapter(n):
    torch.manual_seed(670)
    net=Sequence().eval()
    x,t=inputs(np.zeros((n,80,64),np.uint8),['본문']*n)
    with torch.inference_mode():
        assert torch.allclose(One(net)(x,t),net(x,t[None],torch.tensor([n-1])),atol=1e-5)


def test_calibration_excludes_diagnostics():
    dev=rows(R/'dev.jsonl')
    policy=json.loads((R/'policy.json').read_bytes())
    assert tune(dev)==policy==tune([r for r in dev if r['source']=='66b'])
    regress=[r for r in dev if r['source']=='66']
    assert len(regress)==2
    for r,j in zip(regress,[0,1]):
        pred=decide(r,policy)
        assert pred[j]['decision'] is None and j+2 in r['retry_pages']
        assert pred==decide(dict(r,truth=[1],issuer='unseen',packet=1234),policy)


def test_invalid():
    with pytest.raises(ValueError):
        run(b'',None,None)
    with pytest.raises(ValueError):
        run(b'%PDF-',None,None,mode='unknown')
    bad=dict(rows(R/'dev.jsonl')[0])
    bad['z'][0]=float('nan')
    with pytest.raises(ValueError):
        decide(bad,json.loads((R/'policy.json').read_bytes()))


def test_no_secondary_when_confident(monkeypatch):
    import stage67.engine as engine
    monkeypatch.setattr(engine,'read',lambda pdf:(np.ones((2,80,64),np.uint8),['서식1','서식2기업지원사업신청서'],[],0))
    def fail(*args):
        raise AssertionError('unexpected second pass')
    r,_=run(b'%PDF-1',lambda *_:[6.],fail)
    assert not any(r['mask']) and r['retry_pages']==[]


def test_short_text_requires_secondary(monkeypatch):
    import stage67.engine as engine
    monkeypatch.setattr(engine,'read',lambda pdf:(np.ones((2,80,64),np.uint8),['서식1','서식2'],[],0))
    r,_=run(b'%PDF-1',lambda *_:[6.],lambda *_:[2.])
    assert r['mask']==[True] and r['w']==[2.] and not r['retry_pages']


def test_review_always_blocks():
    for r in rows(R/'new.jsonl'):
        assert all(e['review']==(e['decision'] is None) for e in r['outputs'])
        assert all(a['review']<=b['review'] for a,b in zip(r['outputs'],extra(r,r['outputs'])))


def test_pair_disagreement():
    h=signals('신청서','본문')
    r=dict(h=[h],k=[h],z=[-1.],w=[2.],ocr=0)
    e=decide(r,json.loads((R/'policy.json').read_bytes()))[0]
    assert e['decision'] is None and 'model_conflict' in e['flags']
    assert reread(.01,h)
