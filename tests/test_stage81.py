import copy
import pytest
from stage81.policy import roster,heading,revise
from stage81.queue import protected
from stage81b.policy import extract,revise as secondary
from stage81.plan import R,spec
from stage81b.plan import spec as extra
from audit81 import rows,check_signal
from audit81b import validate

@pytest.mark.parametrize('line,wanted',[
 ('사업계획서 ※ 2. 주요 사업 개요','사업계획서'),
 ('|사업능력 평가서 |','사업능력평가서'),
 ('Ⅲ. 세부 사업계획서',''),
 ('응시원서 작성요령',''),
 ('이력서 작성예시',''),
 ('[별지제2호] 자기 소개서','자기소개서'),
 ('사업계획서 및 동의서',''),
 ('서류 목록 작성요령 이력서',''),
 ('','')])
def test_headings(line,wanted):
    assert heading(line)==wanted

def test_each_scope():
    result=roster(['','입주신청서, 사업계획서 및 사업능력평가서 등 (붙임양식) 각 1부'])
    assert [x['title'] for x in result]==['입주신청서','사업계획서','사업능력평가서']
    assert all(x['page']==2 for x in result)
    assert not roster(['사업계획서 작성예시 1부','이력서 작성요령','경력기술서'])

def example():
    b=dict(split=0,flags=[],priority=.3,decision=0,review=False)
    return dict(group='sample',packet=1,prior81=[b],z=[-1],relation=['none'],
        prior78=[b],window=[dict(single=.1,context=.2)],
        title81=['사업계획서','사업능력평가서'],first_title=['사업계획서','사업능력평가서'],
        list81=roster(['사업계획서 및 사업능력평가서 각 1부']))

def test_two_wrong_heads():
    r=example()
    orig=copy.deepcopy(r)
    e=revise(r)[0]
    assert e['split']==1 and e['review'] and e['decision'] is None
    assert 'shared_merge_risk' in e['flags'] and r==orig
    e=revise(r,listed=False)[0]
    assert not e['split'] and e['review'] and e['decision'] is None

def test_mismatched_notice_and_repeated_title():
    r=example()
    assert not revise(dict(r,list81=roster(['이력서 1부'])))[0]['split']
    assert not revise(dict(r,relation=['ordered']))[0]['split']
    assert not revise(dict(r,title81=['사업계획서']*2))[0]['split']

def test_zero_review_budget():
    r=example()
    q=protected([dict(r,new=revise(r))])
    assert q['capacity']==0 and len(q['waiting'])==1 and not q['automatic_registration']

def test_duplicate_packets_and_drop():
    r=example()
    r['new']=revise(r)
    with pytest.raises(ValueError):
        protected([r,r])
    with pytest.raises(ValueError):
        protected([dict(r,prior81=r['new'],new=r['prior81'])])

def test_old_rank_stress():
    data=[dict(x,prior81=x['new'],new=x['reranked']) for x in rows(R.parent/'80b/output.jsonl') if x['group']=='skew']
    q=protected(data)
    assert q['capacity']==7
    assert (q['review_now'][5]['packet'],q['review_now'][5]['right'])==(3,3)
    assert all(e['protected'] for e in q['review_now'])

@pytest.mark.parametrize('left,right,change',[
 ('별지 제1호 입주신청서','별지 제2호 사업계획서',True),
 ('신청체크리스트(특기)','신청체크리스트[일반]',True),
 ('신청체크리스트(특기)','신청체크리스트(특기)',False),
 ('[별지1] 신청서','[별지1] 신청서',False),
 ('창업계획서','일반 설명',False)])
def test_codes(left,right,change):
    r=example()
    r.update(title81=['',''],structure81=extract([left,right]),stage81=r['prior81'])
    assert bool(secondary(r)[0]['split'])==change

def test_subsection():
    r=example()
    r.update(stage81=[dict(r['prior81'][0],split=1)],structure81=extract(['사업계획서','Ⅲ.세부사업계획서']))
    e=secondary(r)[0]
    assert not e['split'] and e['review'] and e['decision'] is None

def test_dev():
    dev=rows(R/'dev.jsonl')
    assert len(dev)==5
    for r in dev:
        check_signal(r)
        j=0 if r['group']=='reordered' else 1
        assert not r['prior81'][j]['split']
        assert r['new'][j]['split'] and r['new'][j]['review']
        assert r['bare'][j]['review'] and not r['bare'][j]['split']

def test_separation():
    assert set(spec()['issuers']).isdisjoint(extra()['issuers'])
    assert len(extra()['docs'])==36

def test_tamper():
    r=rows(R.parent/'81b/dev.jsonl')[0]
    r['new'][0]['split']^=1
    with pytest.raises(ValueError):
        validate(r)

def test_body_warning_only():
    from stage81c.policy import observe,warn
    r=example()
    x=warn(dict(r,body=observe(['사업계획 요약서','1. 운영 여건']),stage81b=r['prior81']))[0]
    assert not x['split'] and x['review'] and x['decision'] is None
    assert x['flags']==['after_summary']
    y=warn(dict(r,body=observe(['사업계획서','2. 운영 여건']),stage81b=r['prior81']))[0]
    assert not y['review']

def test_dev_silent_cases():
    from audit81c import check,R as last
    for r in rows(last/'dev.jsonl'):
        check(r)
        j=1 if r['group']=='reordered' else 2
        if r['group'] in ('original','reordered'):
            assert not r['stage81b'][j]['review']
            assert r['new'][j]['review'] and not r['new'][j]['split']

def test_history_disjoint():
    from stage81c.plan import spec as last
    assert set(last()['issuers']).isdisjoint(set(spec()['issuers'])|set(extra()['issuers']))
