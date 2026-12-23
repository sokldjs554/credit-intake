import json
from pathlib import Path
import pytest
from stage66 import calibrate as a
from stage66b import calibrate as b
from stage66.infer import evidence
from stage66.policy import signal
from stage66b.policy import anchored,decide
from stage66b.infer import run
from stage66b.review import queue
from check66 import verify
from audit60 import rows


def hint(left,right,sparse=False):
    return dict(evidence(left,right),sparse=sparse)


@pytest.mark.parametrize('left,right,answer',[
    ('신청인서명','뒷면신청서',0),
    ('신청서','기업현황서',1),
    ('서식1신청서','서식1계획서',0),
    ('서식1신청서','서식2동의서',1),
    ('신청서귀하','개인정보활용동의서',1),
    ('신청서','2.추진계획',0),
    ('지원신청서및사업계획서','사업계획서',0)])
def test_continuity(left,right,answer):
    assert signal(hint(left,right))[0]==answer


@pytest.mark.parametrize('m',[a,b])
def test_fit_and_failure_replay(m):
    stream=rows(m.R/'dev.jsonl') if m is a else b.development()
    policy=m.tune(stream)
    assert policy==json.loads((m.R/'policy.json').read_bytes())
    records=m.replay(stream,policy)
    assert records==json.loads((m.R/'regression.json').read_bytes())
    orig=[d for d in records if d['variant']=='original']
    if m is a:
        assert len(orig)==5 and all(d['fixed'] for d in orig)
    else:
        assert len(orig)==3 and all(d['review'] for d in orig)


def predict(h,z=4.,w=3.):
    row=dict(ocr=0,hints=[h],logits=[z],second=[w])
    policy=json.loads((b.R/'policy.json').read_bytes())
    result=decide(row,policy)
    assert result==decide(dict(row,packet=555,truth=[0],issuer='unseen'),policy)
    return result[0]


def test_unmarked_risks():
    e=predict(hint('본문','개인정보동의서',True),-3.,-2.)
    assert e['decision'] is None and e['split']==1 and 'suppressed_heading' in e['flags']
    e=predict(hint('본문','계획서'),3.,-1.)
    assert 'model_conflict' in e['flags'] and e['review'] and e['decision'] is None
    with pytest.raises(ValueError):
        predict(hint('앞','뒤'),float('nan'))


def test_anchor_requires_positive_evidence():
    before=[dict(flags=[],decision=1,review=False,split=1)]
    out=anchored(dict(hints=[hint('앞','기타내용')]),before)
    assert out[0]['decision'] is None and out[0]['review']
    assert before[0]['decision']==1
    assert anchored(dict(hints=[hint('앞','별지2동의서')]),before)==before


def test_empty_or_misaligned():
    with pytest.raises(ValueError):
        run(b'broken',(None,None,{}))
    with pytest.raises(ValueError):
        decide(dict(logits=[],second=[0.],hints=[]),{})
    assert decide(dict(logits=[],second=[],hints=[]),{})==[]


def test_review_blind():
    stream=rows(b.R/'candidate.jsonl')
    q=list(queue(stream,'original'))
    assert q and all(x['decision'] is None and 'truth' not in x for x in q)
    for row in stream:
        for e,f in zip(row['outputs'],anchored(row,row['outputs']),strict=True):
            assert e['split']==f['split'] and e['review']<=f['review']
            assert f['review']==(f['decision'] is None)


def test_integrity():
    for result in verify():
        for group,x in result['counts'].items():
            assert x['prior']['review']==x['matched']['review']
            assert x['candidate']['exact_docs']==x['no_review']['exact_docs']


def test_legacy_strict_replay_and_holdout():
    from stage66b.legacy import trace
    from csv import DictReader
    legacy=list(DictReader(trace().splitlines()))
    assert len(legacy)==19
    assert all(int(x['strict_review']) or int(x['fixed']) for x in legacy)
    assert sum(int(x['silent']) for x in legacy)==2
    with (b.R/'boundaries.csv').open(encoding='utf8') as f:
        for r in DictReader(f):
            if r['candidate']!=r['truth']:
                assert r['review']=='1' and r['decision']==''
