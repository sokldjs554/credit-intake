from pathlib import Path
import json
import pytest
from stage105 import plan
from stage105.audit import audit,read
from stage105.policy import evidence,decide,policy
from stage105.score_vlm import vote,score,fit
from stage105.vision import parse


@pytest.mark.parametrize('a,b,expected',[
    ('개인정보 수집·이용 동의서','개인정보 제3자 제공 대상(1)','consent_attachment'),
    ('개인정보 제3자 제공대상(2)','개인정보 이용 동의자 명단','consent_attachment'),
    ('[서식 18] 확약서 및 청렴계약 이행 서약서','청렴계약이행서약서','compound_title'),
    ('[서식 18] 확약서 및 청렴계약 이행 서약서','[서식 19] 청렴계약이행서약서','serial_restart'),
    ('개인정보 수집·이용 동의서','개인정보 제3자 제공 동의서','none'),
    ('별지 5 신청서','Verification Request Form','bilingual_title'),
    ('원서','시행규칙 [별지 제7호서식]','legal_form'),
    ('제2조 담보','제10조 기한의 이익','running_clause'),
    ('','새 신청서','empty'),
])
def test_pair(a,b,expected):
    assert evidence(a,b)==expected


def test_protect_reverse_and_unmarked():
    for blocked,reverse in [(True,True),(False,False),(False,True)]:
        x=dict(split=0,blocked=blocked,risk=.9)
        assert decide(x,'serial_restart',dict(reverse=reverse,section=False),'unresolved_serial')==0


def test_warning_is_kept_after_override():
    batch=[dict(packet=1,safe=[dict(reason='keep')],signs=[{},dict(reverse=False,sparse=False)],
                evidence=['consent_attachment'])]
    item=dict(packet=1,right=2,split=1,rank=1,blocked=True,risk=.003,signal='none',shortlist=False)
    r,=policy([item],batch)
    assert r['review'] and r['changed'] and r['after']==0 and not r['automatic_registration']
    with pytest.raises(ValueError):
        policy([],batch)


def test_vlm_abstains_on_invalid():
    assert parse('YES.')=='START' and parse('not sure')=='UNKNOWN'
    assert score(dict(finite=True,first=[['No',.9]])) is None
    assert score(dict(finite=False,first=[['No',.5],['Yes',.5]])) is None
    for q in (None,float('nan'),.25,.254):
        assert vote(q,.25)=='UNKNOWN'
    with pytest.raises(ValueError):
        fit({1:dict(finite=True,first=[['No',.9]])},{1:0})


def test_frozen_holdout():
    spec=plan.spec()
    assert len({p for d in spec['docs'].values() for p in d['pixels']})==35
    assert all(d['max_prior']<.94 for d in spec['docs'].values())
    report,rows,_=audit('external',plan.R/'external')
    assert report['automatic_registration'] is False
    assert sum(r['error_before']-r['error_after'] for r in rows)==report['total']['fixed']-report['total']['lost']
    assert all(g['priority']<=g['edges']//5 for g in report['groups'].values())


@pytest.mark.parametrize('mutation',['swapped','unreviewed','registration'])
def test_guard_against_tampering(tmp_path,mutation):
    src=plan.R/'external'
    data=read(src/'decisions.jsonl')
    rows=data[0]['rows']
    if mutation=='swapped':
        rows.reverse()
    elif mutation=='unreviewed':
        next(x for x in rows if x['priority'])['review']=False
    else:
        rows[0]['automatic_registration']=True
    (tmp_path/'trace.jsonl').write_bytes((src/'trace.jsonl').read_bytes())
    (tmp_path/'decisions.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in data))
    with pytest.raises(ValueError):
        audit('external',tmp_path)
