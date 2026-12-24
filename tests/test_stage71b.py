import pytest
from audit71b import R,checks,rows,build,analyze,development
from stage71b.plan import spec
from stage71b.policy import signals,refine
from stage71b.queue import schedule

def test_confirmation_disjoint():
    from stage71.plan import spec as first
    s=spec()
    assert set(first()['issuers']).isdisjoint(s['issuers'])
    assert len(s['docs'])==77 and len(set(s['issuers']))==12
    assert len({p for d in s['docs'].values() for p in d['pixels']})==106
    assert max(d['max_prior'] for d in s['docs'].values())<.94

@pytest.mark.parametrize('v',['original','reordered','skew','low','jpeg'])
def test_roster_regression(v):
    a=analyze(development()[v])[2]
    case=next(e for e in a if e['packet']==20 and e['right']==(5 if v=='reordered' else 6))
    assert case['guard']==1 and case['new']==case['y']==0
    assert case['new_flag'] and case['decision'] is None
    if v in ('jpeg','low','skew'):
        assert case['raw']==0

@pytest.mark.parametrize('right,split',[
 ('창업지원교육 신청자명단',0),('별지3창업지원교육 신청자명단',1),
 ('관광객명단',1),('창업지원교육 결과보고서',1)])
def test_independent_number_preserved(right,split):
    a=dict(split=1,priority=0,reason='old',flags=[])
    r=dict(z=[1],guard=[a],first71=[dict(a,start=.98)],ctx=[dict(index=False)],
           h=[dict(strict_number=False,front=False)],link=signals(['창업지원교육신청서',right]))
    e=refine(r)[0]
    assert e['split']==split
    if split==0:
        assert e['review'] and e['decision'] is None

def test_no_bypass():
    s=rows(R/'output.jsonl')
    for r in s:
        checks(r)
    assert all(e['status']=='waiting' for e in schedule(s,0))
    s[0]['new'][0]['split']^=1
    with pytest.raises(ValueError):
        checks(s[0])

def test_reports():
    for name,body in build().items():
        assert (R/name).read_bytes()==body.encode('utf8')
