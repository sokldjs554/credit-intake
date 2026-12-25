from copy import deepcopy
import pytest
from audit77 import development,check,ablate
from stage77.plan import jobs,spec
from stage77.policy import heading,revise,route
from stage77.queue import schedule
from stage77.budget import triage
from stage77.context import scan
from stage77.engine import export


@pytest.fixture(scope='module')
def cases():
    return {(r['group'],r['packet']):r for r in development()[0]}


@pytest.fixture
def gap(cases):
    return deepcopy(cases['jpeg',8])


def test_holdout():
    s=spec()
    assert len(list(jobs()))==78 and len(s['docs'])==58 and len(s['issuers'])==13
    assert sum(d['pages'] for d in s['docs'].values())==80


def test_missing_unmarked(gap):
    b=gap['baseline'][3]
    assert not b['review'] and b['split']==0
    assert route(gap)[4]=='gap'
    assert gap['context'][4]['code']=='서식3'
    a=revise(gap)[3]
    assert a['split']==1 and a['reason']=='read_missing_id'
    assert a['review'] and a['decision'] is None and a['priority']==b['priority']


@pytest.mark.parametrize('code',['','서식2','서식3-1','서식7'])
def test_gap_without_exact_id(gap,code):
    gap['context'][4]['code']=code
    a=revise(gap)[3]
    assert not a['split'] and a['review'] and a['decision'] is None
    assert a['priority']>gap['baseline'][3]['priority']


@pytest.mark.parametrize('name,key',[('evidence','reference'),('signals74','chapter'),
                                    ('topics','budget'),('markers','subform')])
def test_no_override(gap,name,key):
    gap[name][4][key]=True
    a=revise(gap)[3]
    assert not a['split'] and a['review']


@pytest.mark.parametrize('g,j',[('original',7),('reordered',6),('jpeg',7),('low',7)])
def test_annex(cases,g,j):
    r=cases[g,6]
    a=revise(r)[j-2]
    assert r['baseline'][j-2]['split']==1
    assert a['split']==0 and a['review'] and a['decision'] is None
    assert a['reason']=='linked_roster' and r['context'][j-1]['calls']==2


@pytest.mark.parametrize('key,value',[('roster',False),('parent',False),
                                     ('standalone',True),('code','서식5')])
def test_no_unsupported_attachment(cases,key,value):
    r=deepcopy(cases['jpeg',6])
    r['context'][6][key]=value
    a=revise(r)[5]
    assert a['split'] and a['review'] and a['priority']>r['baseline'][5]['priority']


def test_heading():
    assert heading('팀 구 성 원 현 황')['roster']
    assert heading('서식 10. 참여 신청서')['code']=='서식10'
    assert heading('팀 구성원 현황 확인서')['standalone']
    assert not heading('제3절 일반 현황')['roster']


def test_cannot_bypass(gap):
    gap['new'][3].update(review=False,decision=1,flags=[])
    with pytest.raises(ValueError):
        schedule([gap],0)
    with pytest.raises(ValueError):
        check(gap)


def test_invalid_extra_read(gap):
    gap['context'][0]['calls']=1
    with pytest.raises(ValueError):
        check(gap)


def test_non_trigger_needs_no_pdf(cases):
    r=cases['original',1]
    assert not any(route(r))
    assert not any(e['calls'] for e in scan(None,r))


def test_unchanged_ranking_input(cases):
    for r in cases.values():
        old=deepcopy(r)
        for a,b in zip(ablate(r,'rank_only'),r['baseline'],strict=True):
            assert dict(a,priority=b['priority'])==b
        assert r==old


def test_capacity(cases):
    batch=[r for (g,i),r in cases.items() if g=='jpeg']
    report=triage(batch)
    assert len(report['review_now'])==12 and report['waiting']
    assert not report['automatic_registration']
    assert all(e['decision'] is None for e in report['waiting'])


def test_export(gap):
    result=export(b'public',gap)
    assert result['guard']['pairs'][3]['split']==0
    assert result['new']['pairs'][3]['split']==1
