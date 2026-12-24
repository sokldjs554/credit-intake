import pytest
from audit71c import R,checks,rows,build,analyze,development
from stage71c.policy import signals,refine
from stage71c.plan import spec
from stage71c.queue import schedule

def test_disjoint_confirm():
    from stage71.plan import spec as first
    from stage71b.plan import spec as second
    s=spec()
    assert set(s['issuers']).isdisjoint(first()['issuers']+second()['issuers'])
    assert len(s['docs'])==67 and len(set(s['issuers']))==13
    assert len({p for d in s['docs'].values() for p in d['pixels']})==111
    assert max(d['max_prior'] for d in s['docs'].values())<.94

def test_consent_scope_ends():
    x=signals(['[서식2]동의서및서약서','정보제공서약서','개인정보동의서',
               '[서식3]기타동의서','개인정보동의서'])
    assert [q['inside'] for q in x]==[True,True,False,False]
    assert x[2]['number']
    assert not signals(['신청서','동의서'])[0]['inside']

@pytest.mark.parametrize('top,raw,answer',[('참고2별도자료',0,1),('제2항참고2자료',0,0),
       ('3참여자명단',0,0),('(3쪽중2쪽)개인정보동의서',1,0),('[서식3]참여자명단',0,1)])
def test_semantics(top,raw,answer):
    e=dict(split=int(not raw) if top!='제2항참고2자료' else 0,reason='prior',flags=[],priority=.25,start=.6)
    r=dict(second71=[e],scope=signals(['이전쪽',top]),link=[{}],z=[1 if raw else -1])
    a=refine(r)[0]
    assert a['split']==answer
    if a['split']!=raw or a['split']!=e['split']:
        assert a['review'] and a['decision'] is None

def test_repair():
    for v,p in development().items():
        e=analyze(p)[2]
        if v in ('original','reordered'):
            for i,j in [(4,7),(10,9),(10,10)]:
                a=next(q for q in e if q['packet']==i and q['right']==j-int(v=='reordered'))
                assert a['y']==a['new']!=a['guard'] and not a['guard_flag'] and a['new_flag']

def test_verify():
    s=rows(R/'output.jsonl')
    for r in s:
        checks(r)
    assert all(e['status']=='waiting' for e in schedule(s,0))
    s[0]['second71'][0]['split']^=1
    with pytest.raises(ValueError):
        checks(s[0])

def test_rebuild_reports():
    for f,v in build().items():
        assert (R/f).read_bytes()==v.encode('utf8')

def test_blind_unmarked_gap():
    from stage71c.blind import record,compare
    data=b'%PDF-demo'
    x=record(data,[1,2])
    pairs=[dict(left=i,right=i+1,split=0,review=False,decision=0,flags=[]) for i in (1,2)]
    r=dict(new=dict(pages=3,pairs=pairs),guard=dict(pairs=pairs),pdf=x['pdf'])
    assert compare(data,x,r)['needs_review']==[2]
    with pytest.raises(ValueError):
        compare(data,record(data,[2]),r)
    with pytest.raises(ValueError):
        compare(b'%PDF-other',x,r)
    with pytest.raises(ValueError):
        record(data,[1,0])
