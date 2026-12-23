import json
import fitz
import numpy as np
import pytest
import torch
from stage65.model import inputs,Sequence
from stage65.policy import fit,propose,guard,band
from stage65.infer import signals,report,run,load
from stage65.plan import R,spec,accept,jobs
from stage65.train import sample,batch
from stage65.review import queue
from stage65.data import packets
from audit65 import reconstruct,rows
from check65 import verify


def make(n):
    return np.zeros((n,80,64),np.uint8),['신청서']*n,['신청서']*n


def test_target_and_weight():
    a=sample([dict(pages=1),dict(pages=3,title='융자신청서'),dict(pages=1)],*make(5))
    assert a[3].tolist()==[1,0,0,1]
    assert a[4].tolist()==pytest.approx([1,1.6,1.6,1])
    with pytest.raises(ValueError):
        sample([dict(pages=2)],*make(3))


@pytest.mark.parametrize('context',[True,False])
def test_no_other_packet_or_padding_influence(context):
    a=sample([dict(pages=3)],*make(3))
    b=sample([dict(pages=5)],*make(5))
    net=Sequence(context).eval()
    with torch.no_grad():
        out=net(*batch([a,b])[0])
        assert out.shape==(6,)
        assert torch.allclose(out[:2],net(*batch([a])[0]),atol=1e-5)
        assert torch.allclose(out[2:],net(*batch([b])[0]),atol=1e-5)


def test_context_changes_and_trains():
    net=Sequence().eval()
    a=sample([dict(pages=4)],*make(4))
    x,t,l=batch([a])[0]
    z=net(x,t,l)
    t2=t.clone()
    t2[0,-1,:]=0.
    assert (net(x,t2,l)[0]-z[0]).abs()>1e-8
    z.sum().backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in net.parameters())


@pytest.mark.parametrize('a,b,model,expected',[
    ('지원신청서','(뒷면) 개인정보 동의',1,0),
    ('[붙임1] 신청서','[붙임1] 사업 정보',1,0),
    ('[붙임1]','[붙임2] 사업계획서',0,1),
    ('신청인 서명','개인정보 동의서',0,1),
    ('사업계획서','2.사업 실적',1,0),
])
def test_guard_holds_conflict(a,b,model,expected):
    row=guard([dict(p=.7,raw=.8,review=False,split=model)],[signals(a,b)])[0]
    assert row['split']==expected and row['conflict'] and row['review']
    assert row['decision'] is None


def test_calibration():
    assert band(7)=='short' and band(8)=='long'
    with pytest.raises(ValueError):
        fit([([4,-1],[1,0])])
    cfg=fit([([1,-4],[0,1]),([3,-2]*4,[1,0]*4)])
    for n in (1,5):
        assert [e['split'] for e in propose([.01,-.01]*n,cfg)]==[1,0]*n
    with pytest.raises(ValueError):
        propose([float('nan')],cfg)


def test_reject_checkpoint(tmp_path):
    torch.save(Sequence().state_dict(),tmp_path/'sequence.pt')
    (tmp_path/'training.json').write_bytes((R/'training.json').read_bytes())
    with pytest.raises(ValueError,match='incorrect model'):
        load(tmp_path)


def test_bad_pdf_and_single(monkeypatch):
    monkeypatch.setattr('stage64.data.ocr',lambda crop:'')
    policy=json.loads((R/'training.json').read_bytes())['variants']['sequence']['policy']
    with fitz.open() as doc:
        doc.new_page()
        data,_=run(doc.tobytes(),(None,policy))
        assert report(data)==dict(pages=1,ocr_pages=1,pairs=[],automatic_registration=False)
    with pytest.raises(ValueError):
        run(b'not a pdf',(None,{}))


def test_risk_budget():
    c=dict(multi_exact=2,multi_hit=2,exact_docs=4,fp=1,fn=0,silent=0,silent_fp=0,
           review=3,edges=10)
    b=dict(c,multi_exact=1,multi_hit=1)
    assert accept(b,c)
    for field in ('silent','silent_fp','review','fp','fn'):
        assert not accept(b,dict(c,**{field:c[field]+1}))


def test_offline_and_redaction():
    s=verify()
    assert s['counts']['original']['guarded']['multi']==7
    assert len(list(jobs()))==63
    assert len(spec()['packets'])==16
    q=list(queue(rows(R/'sequence.jsonl'),'original'))
    assert q and all(x['decision'] is None and 'truth' not in x for x in q)
    assert s['automatic_registration'] is False
