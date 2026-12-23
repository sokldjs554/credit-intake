import json
import pytest
import fitz
import torch

from audit64 import eligible, R, rows
from check64 import verify
from stage64.calibrate import fit, apply, metrics
from stage64.infer import load, prepare, run, report
from stage64.model import Boundary, pair_text
from stage64.review import pending
from stage64.splits import lineage


def test_recalculate_and_check_splits():
    assert (R/'splits.csv').read_bytes()==lineage().encode()
    s=verify()
    assert not any(s['gate'].values())
    assert s['counts']['original']['fusion']['silent']==1
    assert s['counts']['original']['fusion']['silent_fp']==5


def test_reject_unflagged_or_excess_review():
    c=dict(exact_docs=4,fn=1,fp=1,review=3,edges=10,silent=0,silent_fp=0)
    b=dict(c,exact_docs=3)
    assert eligible(c,b)
    for k,v in [('review',4),('silent',1),('silent_fp',1),('fn',2),('fp',2),('exact_docs',3)]:
        assert not eligible(dict(c,**{k:v}),b)


def test_calibrate_extremes():
    with pytest.raises(ValueError):
        fit([1.],[1])
    policy=fit([-12.,-1.,0.,15.],[0,0,1,1])
    assert apply(-1e4,policy)['p']<apply(0.,policy)['p']<apply(1e4,policy)['p']
    with pytest.raises(ValueError):
        apply(float('nan'),policy)
    assert metrics([(0.,0),(1.,1)])=={'brier':0.,'ece':0.}
    assert metrics([(.5,1),(.5,0)])=={'brier':.25,'ece':0.}


def test_pending_rejects_answer_leakage():
    queue=pending(rows(R/'fusion.jsonl'),'original')
    assert len(queue)==22
    for x in queue:
        assert set(x)=={'group','packet','left','right','p_start','proposal','decision'}
        assert x['decision'] is None
    r=report(rows(R/'fusion.jsonl')[0])
    assert r['pairs'][6]['decision'] is None
    assert not r['automatic_registration']


def test_header_only_input():
    assert pair_text('제1조 계약서','제1조 계약서').shape==pair_text('','').shape
    assert not (pair_text('가입신청서','제2조 신청서의 효력')==
                pair_text('가입신청서','가입신청서')).all()


@pytest.mark.parametrize('mode',['cnn','vit','text','cnn_text','vit_text','fusion'])
def test_gradient_in_all_branches(mode):
    model=Boundary(mode)
    z=model(torch.rand(3,2,1,80,64),torch.rand(3,len(pair_text('',''))))
    assert z.shape==(3,)
    torch.nn.functional.binary_cross_entropy_with_logits(z,torch.tensor([0.,0.,1.])).backward()
    assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters())


def test_wrong_weights(tmp_path):
    torch.save(Boundary('fusion').state_dict(),tmp_path/'fusion.pt')
    (tmp_path/'training.json').write_bytes((R/'training.json').read_bytes())
    with pytest.raises(ValueError,match='incorrect model'):
        load(tmp_path)


def test_one_page(monkeypatch):
    monkeypatch.setattr('stage64.data.ocr',lambda image:'')
    with fitz.open() as doc:
        doc.new_page()
        result,_=run(doc.tobytes(),(None,None))
        assert report(result)==dict(pages=1,ocr_pages=1,pairs=[],automatic_registration=False)
        for _ in range(20):
            doc.new_page()
        with pytest.raises(ValueError):
            prepare(doc.tobytes())
    with pytest.raises(ValueError):
        prepare(b'invalid')
