from copy import deepcopy
import json,pytest,torch
from pathlib import Path
from stage83.reset import reset,revise
from stage83.replay import check
from stage84.train import load
from stage84.data import R,features
from stage85.engine import predict,runtime
from stage85.policy import process,inbox
from stage86b.policy import cue,recover
from stage86c.policy import adjacent,appendix,decide,queue
from stage86c.engine import inspect as report
from stage81.queue import protected
from stage88.flow import sample,read,approve,inspect,schema_review
from stage88.exercise import STAMP,DECISIONS,exercise
from hashlib import sha256

def read_rows(stage):
    return [json.loads(line) for line in (R/stage/'output.jsonl').read_bytes().splitlines()]

def test_previous_replay():
    traces=check(R/'82b/output.jsonl')
    assert traces==json.loads((R/'83/regression.json').read_bytes())
    assert sum(x['before']for x in traces)==1 and sum(x['after']for x in traces)==0

def test_reset_needs_both():
    r=next(r for r in read_rows('82b') if r['packet']==3 and r['group']=='reordered')
    old=deepcopy(r)
    a=revise(r)[-1]
    assert a['split']==1 and a['decision'] is None and r==old
    r['window'][-1]['single']=.89
    assert revise(r)[-1]['split']==0 and revise(r)[-1]['review']

@pytest.mark.parametrize('change',[dict(guide=True),dict(part=True),dict(continued=True),
                                    dict(back=True),dict(code='별첨1'),dict(code='서식2'),dict(code='')])
def test_reset_veto(change):
    p=dict(code='서식1',guide=False,part=False,continued=False,back=False)
    assert not reset(dict(code='서식5'),dict(p,**change))

def test_head():
    r=read_rows('86c')[0]
    base=predict(r,runtime())
    assert base==pytest.approx(r['p84'],abs=1e-6)
    r.update(packet=4,group='other',issuer='other',reference=[1])
    assert predict(r,runtime())==base
    r['window'][0]['context']=float('nan')
    with pytest.raises(ValueError):features(r,0)

@pytest.mark.parametrize('bad',[float('nan'),float('inf'),-.01,1.22])
def test_score_bad(bad):
    r=read_rows('86c')[0]
    with pytest.raises(ValueError):process(r,[bad]+r['p84'][1:],r['signs'])

def test_no_unmark():
    r=read_rows('86c')[0]
    i=next(i for i,e in enumerate(r['new'])if e['review'])
    r['trial'][i]['review']=False
    with pytest.raises(ValueError):inbox([r])

def test_guarded_ranks():
    for name in ['original','jpeg','reordered','low','skew']:
        batch=[r for r in read_rows('86c') if r['group']==name]
        a=protected(batch)
        b=queue(batch)
        key=lambda t:(t['packet'],t['right'])
        assert list(map(key,a['review_now']))==list(map(key,b['review_now']))
        assert len(b['review_now'])<=sum(len(r['new']) for r in batch)//5
        assert not b['automatic_registration']
        assert all(e['decision']is None for e in b['waiting']+b['review_now'])

def test_route_mismatch():
    r=read_rows('86c')[0]
    with pytest.raises(ValueError):recover(r,{'900':''})
    with pytest.raises(ValueError):decide(r,{'200':True})

@pytest.mark.parametrize('s,t,ok',[('1/4','2/4',True),('1/4','2/5',False),('0/4','1/4',False),
                                   ('4/4','5/4',False),('1/4','3/4',False),('1/3','제2/3',False)])
def test_folio(s,t,ok):assert adjacent(s,t)==ok

def test_text_vetoes():
    assert not cue('title','작성요령 위임장')
    assert not cue('article','제1조 업무범위')
    assert not appendix('뒷면 대상업종 코드번호')
    assert appendix('대상업종 코드번호')

def test_synthetic_http():
    data=sample()
    pages=read(data)
    assert inspect(pages,[0]*5,STAMP)['state']=='needs_review'
    proposal,flags=schema_review(pages,[0]*5)
    assert proposal==DECISIONS and flags==[3,4,5,6]
    report=dict(pdf=sha256(data).hexdigest(),proposals=proposal)
    for pdf,choices in [(data,proposal[:-1]),(data+b' ',proposal),(data,[0]*5)]:
        with pytest.raises(ValueError):approve(pdf,report,choices,STAMP)
    checked=approve(data,report,proposal,STAMP)
    assert checked['snapshot']['requested_krw']=='12000000'
    assert exercise(checked)==json.loads((R/'88/flow.json').read_bytes())['faults']

@pytest.mark.parametrize('label,value',[('신청금액','20원'),('신청금액','0원'),('신청일','2026-03-32'),
                                      ('예금주','다른회사'),('만료일','2025-01-31')])
def test_kie_hold(label,value):
    pages=read(sample())
    match=next(r for p in pages for r in p if r['label']==label)
    match['value']=value
    checked=inspect(pages,DECISIONS,STAMP)
    assert checked['state']=='needs_review' and checked['snapshot'] is None

def test_title_must_have_fields():
    pages=read(sample())
    pages[2]=pages[2][:1]
    assert not schema_review(pages,[0]*5)[0][1]


def test_t4_evidence():
    from stage87.audit import summarize
    d=json.loads((R/'87/gpu87-result.json').read_bytes())
    assert summarize(d)==(R/'87/gpu87.csv').read_text()


@pytest.mark.parametrize('key,value',[('correct',425),('flips',1),('max_diff',.01),
                                      ('p50_us',0),('p95_us',0),('ns',[1]*499)])
def test_t4_corrupt_record(key,value):
    from stage87.audit import summarize
    d=json.loads((R/'87/gpu87-result.json').read_bytes())
    d['trt_fp16_allowed']['32'][key]=value
    with pytest.raises(ValueError):
        summarize(d)
