import copy
import json
import pytest
from stage82.plan import spec, R
from stage82.policy import apply, observe
from stage82.queue import exchange, protected
from audit82 import rows,validate

ORDER=['제출은 요약서(2쪽 이내), 사업계획서, 붙임자료 순으로 구성']

def pair(left,right,split=1,notice=(),relation='none'):
    return dict(evidence82=observe([left,right],notice),
                stage81c=[dict(split=split,decision=split,review=False,flags=[],priority=.3)],
                relation=[relation])

@pytest.mark.parametrize('left,right,reason',[
    ('[서식1] 개발진 이력','[서식1]-별지 작성요령','same_form_instructions'),
    ('[서식1] 표지','[서식1] 작성방법 ※작성완료후삭제','same_form_instructions'),
    ('응시 원서','응시원서 작성요령','named_instructions'),
    ('[별지 제3호] 이력서','이력서 기재 방법','named_instructions'),
    ('응시원서','(뒷면) 작성 안내','reverse_instructions'),
    ('개인정보 제공 동의서','2. 제3자 제공에 관한 사항','consent_section')])
def test_attach(left,right,reason):
    r=pair(left,right)
    orig=copy.deepcopy(r)
    e=apply(r)[0]
    assert r==orig and e['split']==0 and e['reason']==reason
    assert e['decision'] is None and e['review']

@pytest.mark.parametrize('left,right',[
    ('서식1 이력서','서식2 이력서 작성방법'),
    ('[서식1-1]이력서','[서식1-2]이력서 작성방법'),
    ('응시원서','이력서 작성요령'),
    ('사업계획서','신청서 작성 안내'),
    ('서식1 사업계획서','서식2 신청서'),
    ('개인정보동의서','서식2 제3자 제공 동의서'),
    ('이력서','이력서'), ('', ''), ('','작성요령')])
def test_do_not_join(left,right):
    assert apply(pair(left,right))[0]['split']==1

def test_summary_needs_both_local_and_notice_evidence():
    right='1. 운영 여건 1.1. 담당 인력'
    r=pair('사업계획 요약서',right,0,ORDER)
    e=apply(r)[0]
    assert e['split']==1 and e['review'] and e['reason']=='listed_body'
    assert r['evidence82']['order']==[1]
    e=apply(pair('사업계획 요약서',right,0))[0]
    assert e['split']==0 and e['review']
    assert not apply(pair('사업계획 요약서',right,0,ORDER,'ordered'))[0]['split']
    assert not apply(pair('사업계획 요약서','1. 단독 항목',0,ORDER))[0]['split']

def test_derived_cues_no_verbatim_text():
    assert '신청인홍길동' not in json.dumps(observe(['신청인홍길동'],[]),ensure_ascii=False)

def test_length_guard():
    with pytest.raises(ValueError):
        apply(dict(pair('',''),relation=[]))

@pytest.mark.parametrize('stage,packet',[('81c',2),('81b',2)])
def test_on_five_previously_missed_cases(stage,packet):
    for r in rows(R/f'dev-{stage}.jsonl'):
        if r['packet']!=packet:continue
        validate(r)
        j=(1 if stage=='81c' else 2)-int(r['group']=='reordered')
        a=r['stage81b'][j]
        b=r['new'][j]
        assert a['split']!=b['split'] and b['review'] and b['decision'] is None

def test_tampering():
    r=rows(R/'dev-81c.jsonl')[1]
    r['new'][1]['review']=False
    with pytest.raises(ValueError):
        validate(r)

def test_exchange_and_fixed_have_same_budget():
    batch=rows(R/'dev-81b.jsonl')[:6]
    old=protected(batch)
    new=exchange(batch)
    assert len(old['review_now'])==len(new['review_now'])==11
    def ids(items):
        return {(x['packet'],x['right']) for x in items}
    assert len(ids(old['review_now'])-ids(new['review_now']))==1
    assert ids(old['review_now']+old['waiting'])==ids(new['review_now']+new['waiting'])
    assert old['blocked_packets']==new['blocked_packets'] and not new['automatic_registration']
    assert sum(e['cue']=='explained' and e['original_rank']<=11 for e in new['waiting'])==1
    assert all(x['decision'] is None for x in new['waiting'])

def test_zero_capacity_and_repeated_packet():
    r=rows(R/'dev-81b.jsonl')[2]
    r={**r,**{k:r[k][:1] for k in ['z','new','prior78','prior81']}}
    assert exchange([r])['review_now']==[]
    with pytest.raises(ValueError):
        exchange([r,r])

def test_plan():
    s=spec()
    assert len(set(s['issuers']))==8
    assert len(s['docs'])==50
    assert all(d['max_prior']<.94 for d in s['docs'].values())
