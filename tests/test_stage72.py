import pytest
from audit72 import development,rows
from stage72.plan import spec
from stage72.policy import number,evidence,decide
from stage72b.plan import spec as second,R
from stage72b.policy import markers,refine
from stage72b.budget import triage

@pytest.mark.parametrize('t,n',[('【8】서식',8),('제17호서식',17),('서식4|신청자',4),('2026년',0),('본문붙임3',0)])
def test_marker(t,n):
    assert number(t)==n

@pytest.mark.parametrize('angle',[-2.25,0.,1.75])
def test_line_estimate(angle):
    import numpy as np
    from stage72.reader import slope,rotate
    x=np.full((600,960),255,np.uint8)
    for y in range(60,550,70):
        x[y:y+2,45:-45]=0
    d,_=slope(rotate(x,angle))
    assert abs(d+angle)<.22

def test_empty_crop():
    from stage72.reader import band,slope
    import numpy as np
    x=np.full((1200,960),255,np.uint8)
    assert slope(x)==(0.,'weak')
    assert band(x).size

def test_conflicting_number():
    ev=evidence(['서식2'],[(1.,'lines',True,'서식3','서식3')])[0]
    assert ev['number']==0 and ev['conflict']

def test_issuer_split():
    a,b=spec(),second()
    assert not set(a['issuers']).intersection(b['issuers'])
    assert len(a['docs'])==45 and len(b['docs'])==17

def test_unmarked_recovery():
    r=next(r for r in development() if r['group']=='skew' and r['packet']==10)
    assert r['prev'][3]['decision']==0
    assert r['evidence'][4]['band_number']==4
    for e in r['new'][2:5]:
        assert e['split'] and e['review'] and e['decision'] is None

def test_credit_and_consent_all_views():
    for r in development():
        if r['packet']==1:
            assert [x['split'] for x in r['new']]==([1,1,0] if r['group']=='reordered' else [0,1,1])

def test_consent_with_own_number_is_not_attached():
    texts=['【2】자금신청서','【3】개인정보동의서','【4】신용조사서']
    r=dict(z=[1.,1.],evidence=evidence(texts,[(0,'native',False,'','')]*3),
           prev=[dict(split=1,flags=[],priority=0,start=1)]*2)
    assert [e['split'] for e in decide(r)]==[1,1]

def batch():
    return [r for r in rows(R/'output.jsonl') if r['group']=='jpeg']

def test_back():
    r=batch()[0]
    assert r['a72'][0]['split']==1
    assert refine(r)[0]['split']==0 and refine(r)[0]['decision'] is None

def test_oversubscribed():
    t=triage(batch())
    assert t['capacity']==len(t['review_now'])==3
    assert len(t['waiting'])==9
    assert all(e['decision'] is None for e in t['waiting'])
    assert 1 in t['blocked_packets'] and not t['automatic_registration']

def test_bypass():
    b=batch()
    b[0]['new'][0].update(review=False,decision=0,flags=[])
    with pytest.raises(ValueError):
        triage(b)

def test_duplicate_or_mixed():
    b=batch()
    with pytest.raises(ValueError):
        triage(b+b)
    b[-1]['group']='skew'
    with pytest.raises(ValueError):
        triage(b)

def test_zero_capacity():
    t=triage(batch()[1:2])
    assert t['capacity']==0 and not t['review_now'] and t['waiting']

def test_independent_form():
    assert markers(['제품설명서기업명'])[0]['product']
    assert not markers(['제품설명서를첨부하세요'])[0]['product']
