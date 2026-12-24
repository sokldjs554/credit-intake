import pytest
from stage73.policy import features,select,propose,SKIP
from stage73.plan import spec,R
from stage73.budget import triage
from stage72.policy import evidence
from stage72b.policy import markers
from audit73 import rows,development,check

def fixture(texts,prior=1,z=1.):
    pages=len(texts)
    old=dict(split=prior,flags=[],review=False,decision=prior,priority=.25,start=.72)
    return dict(topics=features(texts),prev=[old]*(pages-1),markers=markers(texts),
                evidence=evidence(texts,[(0.,'native',False,'','')]*pages),
                z=[z]*(pages-1),ocr=pages)

def last(r):
    return propose(r,r['prev'])[-1]

def test_interior():
    r=fixture(['서식2 사업계획서','세부사업별운영계획','사업비집행계획서총사업비산출근거'])
    x=last(r)
    assert x['split']==0 and x['review'] and x['decision'] is None
    assert x['reason']=='plan_detail'

@pytest.mark.parametrize('title',['서식3사업비집행계획서총사업비','사업비집행계획서기업명총사업비',
                                  '사업비집행계획서','붙임4사업비집행계획서세부항목'])
def test_no_forced_merge(title):
    assert last(fixture(['세부사업별운영계획',title]))['split']==1

def test_new_application_after_plan():
    x=last(fixture(['세부사업추진일정','서식3지원신청서신청기업'],0,-1))
    assert x['split']==1 and x['decision'] is None

def test_backside_with_number():
    x=last(fixture(['서식1지원신청서앞면','서식1지원신청서뒷면'],0,-1))
    assert x['split']==0

def test_reverse_route():
    r=fixture(['서식1지원신청서앞면','서식1연간매출액을기입하세요'],1,-1)
    assert select(r)[1]=='reverse_check' and select(r,False)[1] in SKIP

def test_no_extra_native_ocr():
    from stage73.reader import scan
    r=fixture(['신청서','사업비집행계획서'])
    r['ocr']=0
    assert scan(b'',select(r))[1]==[0,0]

def test_weak_read():
    assert select(fixture(['서식1지원신청서앞면','|필수제출자료|']))[1]=='weak_read'

def test_all_changes_flagged():
    for tag,g in development():
        for batches in g.values():
            for _,edges,_ in batches:
                for e in edges:
                    if e['new']['split']!=int(e['z']>=0):
                        assert e['new']['review'] and e['new']['decision'] is None

def test_changed_route_rejected():
    r=rows(R/'output.jsonl')[0]
    r['routes'][0]='weak_read'
    with pytest.raises(ValueError):
        check(r)

def test_wrong_length():
    r=fixture(['신청서','동의서'])
    r['topics'].pop()
    with pytest.raises(ValueError):
        last(r)

def test_cap_and_pending():
    records=[r for r in rows(R/'output.jsonl') if r['group']=='original']
    q=triage(records)
    assert len(q['review_now'])==q['capacity']==13
    assert q['waiting'] and all(e['decision'] is None and e['packet'] in q['blocked_packets'] for e in q['waiting'])
    assert not q['automatic_registration']

def test_screen():
    s=spec()
    assert len(s['issuers'])==8 and len(s['docs'])==35
    assert sum(d['pages'] for d in s['docs'].values())==73
