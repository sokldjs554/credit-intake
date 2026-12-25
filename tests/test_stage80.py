import copy,json
import pytest
from stage80.plan import spec,R,jobs
from stage80.gpu_check import verify
from stage80.policy import relations,revise
from stage80.budget import triage
from audit80 import rows,validate,score

@pytest.mark.parametrize('texts,expected',[
    (['자기소개서','학업계획서'],['none']),
    (['[서식5] 자기소개서 및 학업계획서','자기소개서','학업계획서'],['first','ordered']),
    (['자기소개서 및 직무수행계획서','자기소개서','[별지 제3호]직무수행계획서'],['first','serial']),
    (['자기소개서 및 연구계획서','자기소개서','다른종류','연구계획서'],['first','none','none']),
    (['입학원서&자기소개서(학업계획서)','자기소개 및 학업계획'],['ordered']),
    (['서류목록 자기소개서 및 학업계획서','자기소개서','학업계획서'],['none','none']),
    (['이력서및경력기술서','이력서','경력기술서'],['first','ordered']),
    (['자기소개서및학업계획서','자기소개서및학업계획서'],['none']),
    (['자기소개서및학업계획서','계획서'],['none']),
    (['제출서류 자기소개서 및 학업계획서','학업계획서'],['none']),
    ([''],[]),
])
def test_order(texts,expected):
    assert relations(texts)==expected

def case(rel='ordered',split=1):
    return dict(group='test',packet=1,z=[.7],relation=[rel],window=[dict(single=.95,context=.90)],
                prior78=[dict(split=split,review=False)],
                prior80=[dict(split=split,flags=[],review=False,decision=split,priority=.2)])

def test_consensus_conflict_is_review_only():
    r=case()
    before=copy.deepcopy(r)
    e=revise(r)[0]
    assert e['split']==0 and e['decision'] is None and 'primary_conflict' in e['flags']
    assert 'correlated_split' in e['flags'] and r==before
    assert revise(r,merge=False)[0]['split']==1
    assert revise(r,rank=False)[0]['priority']==.2
    r['new']=[e]
    q=triage([r])
    assert not q['review_now'] and q['blocked_packets']==[1] and not q['automatic_registration']

def test_no_auto_join():
    assert revise(case('serial'))==case()['prior80']
    e=revise(case('first'))[0]
    assert e['split']==1 and e['review'] and e['decision'] is None
    assert revise(case(split=0))==case(split=0)['prior80']

def test_incomplete_or_duplicate():
    r=case()
    r['new']=revise(r)
    with pytest.raises(ValueError):
        triage([r,r])
    with pytest.raises(ValueError):
        revise(dict(r,relation=[]))

def test_history():
    assert len(list(jobs()))==60 and len(spec()['docs'])==38
    regression=score(rows(R.parent/'79b/output.jsonl'),True)['dev_comparison']
    for k,outside,errors in [('79b',4,14),('rank',0,14),('80',0,10)]:
        selected=[x for x in regression if x['method']==k]
        assert sum(x['outside'] for x in selected)==outside
        assert sum(x['errors'] for x in selected)==errors
        assert not any(x['lost'] for x in selected)

def test_prediction_tampering():
    r=rows(R/'output.jsonl')[0]
    validate(r)
    r['control'][0]['split']^=1
    with pytest.raises(ValueError):
        validate(r)

def test_user_t4():
    g=json.loads((R/'gpu79-result.json').read_bytes())
    assert verify(g)==dict(single=322,context=299)
    g['context']['decision_diff']=1
    with pytest.raises(ValueError):
        verify(g)

def test_secondary_holdout():
    from stage80b.plan import spec as fresh
    from stage80b.risk import rescore,load
    assert set(fresh()['issuers']).isdisjoint(spec()['issuers'])
    model=load()
    assert sum(m['n'] for m in model['groups'].values())==725
    for r in rows(R.parent/'80b/output.jsonl'):
        b=rescore(r,model)
        assert b==r['reranked']
        for old,new in zip(r['new'],b,strict=True):
            assert old['split']==new['split']
            assert not old['review'] or new['review']
            assert 0<=new['risk80b']<=1

def test_invalid_rank_model():
    from stage80b.risk import rescore,load
    r=rows(R/'output.jsonl')[0]
    with pytest.raises(ValueError):
        rescore(r,dict(load(),bias=float('nan')))

def test_gate_rejects_hidden_regression():
    from stage80b.gate import decide,VARIANTS
    data=[dict(group=k,edges=35,budget=7,silent_before=0,silent_after=0,
        outside_before=2,outside_after=1,error=3) for k in VARIANTS]
    assert decide(data)['adopted']
    data[-1]['outside_after']=3
    assert not decide(data)['adopted']
    assert not decide(data)['automatic_registration']
    with pytest.raises(ValueError):
        decide(data[:-1])
