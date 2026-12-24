import pytest
from stage74.policy import cues,needs_block,proof_hint,adjust
from stage74.budget import triage
from stage74.plan import R,spec
from audit74 import check,rows,development

@pytest.mark.parametrize('text,expected',[
    ('필수2.단체등록증',[2]),('필수10참여자서약서',[10]),
    ('필수제출자료',[]),('제출필수3부',[]),('필수1234',[])])
def test_label(text,expected):
    assert cues('',(0,'',False,text,''))['required']==expected

def test_block_when_long_title_has_lost_number():
    assert needs_block('임대료상생협약서[안]','role_mismatch')
    assert not needs_block('서식5임대료상생협약서','role_mismatch')
    assert needs_block('서식5임대료상생협약서','reverse_check')
    assert not needs_block('기업실적매출내역연도별변화','role_mismatch')

def test_hint():
    assert proof_hint('※고유번호증') and not proof_hint('사업자등록번호')

def test_required_disagreement():
    x=next(x for x in rows(R/'dev.jsonl') if (x['packet'],x['group'])==(2,'skew'))
    x['signals74'][5]['required']=[1,2]
    p=adjust(x)[4]
    assert p['decision'] is None and 'label_conflict' in p['flags']
    assert p['split']==x['legacy'][4]['split']

def test_reverse_side_not_split():
    x=next(x for x in rows(R/'dev.jsonl') if (x['packet'],x['group'])==(2,'skew'))
    x['markers'][5]['back']=True
    assert adjust(x)[4]['split']==0

def test_chapter():
    assert cues('Ⅱ.창업계획서1.창업동기',(0,'',False,'',''))['chapter']
    assert not cues('서식2창업계획서',(0,'',False,'',''))['chapter']

def test_regressions():
    d=development()
    for mode,i,j,y in [('skew',2,6,1),('jpeg',2,6,1),('low',3,7,1),('skew',6,4,0)]:
        e=d[mode][i-1][1][j-2]
        assert e['guard']['split']!=e['new']['split']==e['y']==y
        assert e['new']['review'] and e['new']['decision'] is None

def test_budget():
    x=[r for r in rows(R/'output.jsonl') if r['group']=='skew']
    q=triage(x)
    assert q['capacity']==7 and len(q['review_now'])<=7
    assert not q['automatic_registration']
    assert all(e['decision'] is None for e in q['waiting'])
    with pytest.raises(ValueError):
        triage(x+x)

def test_integrity():
    assert len(spec()['issuers'])==6
    x=rows(R/'output.jsonl')[0]
    check(x)
    x['calls'][0]=3
    with pytest.raises(ValueError):
        check(x)
