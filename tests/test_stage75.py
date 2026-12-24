import copy
import json
import numpy as np
import pytest
from audit75 import R, check, development, rows
from stage75.plan import spec, jobs
from stage75.budget import triage
from stage75.queue import schedule
from stage75.region import crop
from stage75.label import parse
from stage75.risk import predict, load, vector
from stage75.policy import apply
from stage75.train import examples, TRAIN, DEV


@pytest.mark.parametrize('s, expected',[
    ('[ 붙임 ５ ] 제목','붙임5'), ('양식 2–1','양식2-1'), ('[별지 제Ⅳ호]','별지4'),
    ('공고 2026',''),('제3장',''),('붙임 0',''),('본문 서식 2',''),('서식XIV','')])
def test_id(s,expected):
    assert parse(s)==expected


def test_isolated_badge():
    page=np.full((1250,960),255,np.uint8)
    assert crop(page)[2] is None
    page[50:90,60:180]=0
    page[59:75,85:91]=255
    kind,box,ink=crop(page)
    assert (kind,box)==('inverse',[60,50,120,40])
    assert ink[18,34]==0 and ink[0,0]==255


@pytest.fixture(scope='module')
def skew():
    return [r for r in rows(R/'output.jsonl') if r['group']=='skew']


def test_holdout():
    train,dev=[{a[0] for a in examples(stages)} for stages in (TRAIN,DEV)]
    fresh={s.replace(' ','') for s in spec()['issuers']}
    assert (len(train),len(dev),len(fresh))==(59,14,14)
    assert not ((train&dev)|((train|dev)&fresh))
    assert len(list(jobs()))==84


def test_ranking_does_not_change_split(skew):
    for r in skew:
        for before,after in zip(r['old'], apply(r,labels=False),strict=True):
            assert before['split']==after['split']
            assert not before['review'] or after['review']


def test_schedule(skew):
    q=triage(skew)
    assert q['capacity']==len(q['review_now'])==q['edges']//5==10
    all_items=q['review_now']+q['waiting']
    assert all(i['decision'] is None for i in all_items)
    assert all_items==sorted(all_items,key=lambda i:-i['priority'])
    assert not q['automatic_registration']
    assert all(i['status']=='waiting' for i in schedule(skew,0))
    with pytest.raises(ValueError):
        schedule(skew*2,10)


def test_protected_flag(skew):
    r=copy.deepcopy(next(r for r in skew if any(x['review'] for x in r['old'])))
    i=next(i for i,b in enumerate(r['old']) if b['review'])
    r['new'][i].update(review=False,flags=[])
    with pytest.raises(ValueError,match='unmarked conflict'):
        schedule([r],10)


def test_no_answer_feature(skew):
    r=skew[0]
    x=vector(r,0,r['old'][0])
    assert not set(x)&{'issuer','packet','group','y','truth'}
    assert len(x)==37 and 0<=predict(load(),x)<=1
    with pytest.raises(ValueError):
        predict(load(),dict(x,y=1))


def test_risk_tamper(skew):
    r=copy.deepcopy(skew[0])
    r['risk'][0]+=0.01
    with pytest.raises(ValueError,match='75 mismatch'):
        check(r)


def test_badge_regressions():
    records=development()[0]
    for packet,right in [(1,11),(2,5)]:
        r=next(r for r in records if r['group']=='skew' and r['packet']==packet)
        b=r['new'][right-2]
        assert not r['old'][right-2]['split'] and b['split'] and b['decision'] is None
        assert r['regions'][right-1]['kind']=='inverse'
        modified=copy.deepcopy(r)
        modified['evidence'][right-1]['back']=True
        guarded=apply(modified)[right-2]
        assert not guarded['split'] and 'serial_conflict' in guarded['flags']


def test_review_export_contract(skew):
    from stage75.engine import export
    from stage72.blind import record, compare
    pdf=b'%PDF-local-check'
    r=skew[0]
    answer=json.loads(json.dumps(export(pdf,r)))
    assert answer['old']==answer['guard']
    q=compare(pdf,record(pdf,[1]*6),answer)
    assert not q['automatic_registration']
    assert q['marked']==[j for j,b in enumerate(r['new'],2) if b['review']]
