import json
import pytest
from audit68 import rows,proposals,flip,analyze
from audit68b import regression
from check68 import verify
from stage67.engine import signals
from stage68.policy import propose,context
from stage68.plan import R,spec,jobs
from stage68b.plan import spec as follow, R as B
from stage68b.policy import structure,decide
from stage68.review import queue


def test_distinct_sources():
    a,b=spec(),follow()
    assert not set(a['issuers'])&set(b['issuers'])
    assert not {v['url'] for v in a['sources'].values()}&{v['url'] for v in b['sources'].values()}
    assert len(set(b['issuers']))==17 and len(b['packets'])==18
    assert len(a['docs'])==147 and len(b['docs'])==72


def test_title_is_not_a_new_form_number():
    text=['[서식1]사업지원신청서 대표 서명 귀하','기술지도사업계획서 신청기업 현황']
    h=signals(*text)
    c=context(text)[0]
    e=propose(-5.,-4.,h,c)
    assert e['split']==0 and e['decision'] is None
    assert 'ambiguous_scope' in e['flags']


def test_number_repair_forces_review():
    text=['서식1지원신청서','[서식2]개인정보이용동의서']
    e=propose(-4.,-4.,signals(*text),context(text)[0])
    assert e['split']==1 and 'override' in e['flags'] and e['decision'] is None


@pytest.mark.parametrize('name',['인력현황','기업대표자소개서','입주동기및지원희망사항','사업계획서요약'])
def test_silent_heading_is_reviewed(name):
    text=['회사명 신청인',name]
    e=propose(-7.,-6.,signals(*text),context(text)[0])
    assert e['review'] and e['decision'] is None


def test_official_front_and_back():
    extra=structure(['서명','시행규칙[별지제호의서식22]개정(제쪽1)','(뒤쪽) 설명'])
    assert extra[0]['official'] and extra[1]['backside']


@pytest.mark.parametrize('value',[float('inf'),float('nan'),float('-inf')])
def test_nonfinite(value):
    with pytest.raises(ValueError):
        propose(0.,value,{},{})


def test_exact_transition_count():
    assert flip(0,dict(split=1),0)=='lost'
    assert flip(1,dict(split=0),0)=='fixed'
    assert flip(1,dict(split=1),0)=='unchanged'


def test_drop_or_tamper_detected():
    r=rows(R/'output.jsonl')[0]
    with pytest.raises(ValueError):
        analyze([r],jobs())
    r['candidate'][0]['split']^=1
    with pytest.raises(ValueError):
        proposals(r)


def test_regression():
    stats,edges=regression()
    checks=[r for r in stats if r['method']=='candidate']
    assert len(checks)==4
    assert all(r['lost']==0 and r['unmarked']==0 for r in checks)
    silent=[r for r in edges if r['source']=='67' and r['group']=='original' and
            not r['prior_review'] and r['prior']!=r['truth']]
    assert len(silent)==10 and all(r['review'] or r['candidate']==r['truth'] for r in silent)


def test_no_annotation_consumption_or_unmarked_override():
    stream=rows(B/'output.jsonl')
    for r in stream:
        assert decide(dict(r,truth=[1],issuer='arbitrary',packet=999))==r['candidate']
        for e,p in zip(r['candidate'],r['previous'],strict=True):
            if e['split']!=e['raw'] or e['split']!=p['split']:
                assert e['review'] and e['decision'] is None
    assert all('truth' not in e and e['decision'] is None for e in queue(stream))


def test_package():
    assert all(not v['automatic_registration'] for v,_ in verify().values())
