import pytest
from stage82b.policy import classify,revise,routes
from stage82b.plan import R,spec
from stage82.plan import spec as earlier
from audit82b import restore,rows

@pytest.mark.parametrize('mode,line,result',[
    ('continuation','3.자격요건확인등을위한동의서효력','consent_subsection'),
    ('continuation','4,개인정보제3자제공동의','consent_subsection'),
    ('continuation','1.자격요건확인',''),
    ('continuation','3.작성요령자격요건확인',''),
    ('list','[이력서서식③]','이력서'),
    ('list','이력서작성요령',''),
    ('list','이력',''),('list','첨부된이력서',''),
    ('short','위임장','위임장'),('short','위임장제출안내',''),
    ('short','위임4','')])
def test_exact_cue(mode,line,result):
    assert classify(mode,line)==result

def test_protected_scans():
    changes=0
    for r in restore(rows(R/'dev.jsonl')):
        if r['group']=='repeat':continue
        for l,h in zip(r['stage82'],r['new'],strict=True):
            assert h['review']==l['review'] and h['priority']==l['priority']
            if l['split']!=h['split']:
                assert l['review'] and h['decision'] is None
                changes+=1
    assert changes==4

def test_missing_prior_and_injected_review():
    data=rows(R/'dev.jsonl')
    r=next(r for r in restore(data) if r['group']=='low' and r['packet']==4)
    assert routes(dict(r,ocr=0))=={}
    assert revise(dict(r,list81=[],reread={}))==r['stage82']
    with pytest.raises(ValueError):
        revise(dict(r,reread={'99':'이력서'}))

def test_distinct_issuers():
    assert set(earlier()['issuers']).isdisjoint(spec()['issuers'])

def test_does_not_use_names_of_files_or_sources():
    r=next(restore(rows(R/'dev.jsonl')))
    assert revise(dict(r,packet=999,group='x',input_sha=None))==r['new']

def test_waiting_cannot_pass():
    from stage82b.desk import queue
    batch=[r for r in rows(R/'output.jsonl') if r['group']=='reordered']
    q=queue(batch)
    assert (q['review_now'][0]['packet'],q['review_now'][0]['right'])==(3,12)
    assert len(q['review_now'])==7 and len(q['waiting'])==15
    assert not q['automatic_registration']
    assert all(x['status']=='waiting' and x['decision'] is None for x in q['waiting'])
    assert all('y' not in x for x in q['review_now'])

def test_rank_stable_across_probes():
    from stage82b.desk import queue
    from stage81.queue import protected
    for variant in ('original','reordered','jpeg','low','skew'):
        batch=[r for r in rows(R/'output.jsonl') if r['group']==variant]
        before=protected(batch,'stage82')
        after=queue(batch)
        for side in ('review_now','waiting'):
            keys=lambda q:[(e['packet'],e['right'],e['rank']) for e in q[side]]
            assert keys(before)==keys(after)
