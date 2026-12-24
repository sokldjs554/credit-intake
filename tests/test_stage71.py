from pathlib import Path
from copy import deepcopy
import pytest
from audit71 import R,build,rows,checks,rank_set,development,analyze,collect,jobs,MODEL
from stage71.plan import spec
from stage71.policy import cues,decide
from stage71.review import review
from stage71.queue import schedule

def test_screening():
    s=spec()
    assert len(set(s['issuers']))==21
    assert len(s['docs'])==111
    hashes=[h for d in s['docs'].values() for h in d['pixels']]
    assert len(set(hashes))==len(hashes)==161
    assert max(d['max_prior'] for d in s['docs'].values())<.94
    assert sum(d['pages']>1 and d['kind']=='application' for d in s['docs'].values())==8

@pytest.mark.parametrize('head,key',[('[붙임서류1]신청서','index'),('불임1.확인서','index'),
    ('③사업요약서','abstract'),('5운영기관은참여기업이제출한신청서를','reference'),
    ('(뒷면)작성요령','inner'),('금원정차주(이하','clause')])
def test_signals(head,key):
    x=cues(['',head])[0]
    assert x[key] and all(type(v) is bool for v in x.values())

def test_preserve_markers():
    for r in rows(R/'output.jsonl'):
        checks(r)
        for z,o,e in zip(r['z'],r['guard'],r['new'],strict=True):
            if o['review'] or o['split']!=e['split'] or e['split']!=int(z>=0):
                assert e['review'] and e['decision'] is None

@pytest.mark.parametrize('case',['short','nan','flip','bypass'])
def test_integrity(case):
    r=rows(R/'output.jsonl')[0]
    if case=='short':
        r['cues'].pop()
    elif case=='nan':
        r['scores'][0][0]=float('nan')
    elif case=='flip':
        r['new'][0]['split']^=1
    else:
        r['new'][0]['decision']=99
    with pytest.raises(ValueError):
        checks(r)

def test_single_page():
    assert decide(dict(ocr=0,mode='native',scores=[],plain=[],z=[],h=[],ctx=[],layout=[],guard=[],cues=[]),MODEL)==[]

def test_dev_failures():
    d=development()
    for v,i,j in [('jpeg',16,2),('low',6,3)]:
        e=next(e for e in analyze(d[v])[2] if e['packet']==i and e['right']==j)
        assert e['guard']!=e['y']==e['raw']==e['new'] and e['new_flag']
    for v,n in [('jpeg',4),('low',2),('skew',4)]:
        a={x['method']:x['unmarked'] for x in analyze(d[v])[1] if x['budget']=='p20'}
        assert a['guard']==n and a['new']==0

@pytest.mark.parametrize('cap',[0,1,28,1000])
def test_limit(cap):
    stream=[r for r in rows(R/'output.jsonl') if r['group']=='jpeg']
    out=schedule(stream,cap)
    assert len(out)==sum(e['review'] for r in stream for e in r['new'])
    assert sum(e['status']=='review_now' for e in out)==min(cap,len(out))
    assert all(e['decision'] is None and 'y' not in e for e in out)
    if cap==28:
        which={(e['packet'],e['right']) for e in out[:28]}
        edges=analyze(collect(rows(R/'output.jsonl'),jobs())['jpeg'])[2]
        assert which=={(e['packet'],e['right']) for e in edges if e['new_p20']}

def test_review_binding():
    pairs=[dict(left=i,right=i+1,split=0,review=True,decision=None,flags=['pending']) for i in [1,2]]
    r=dict(new=dict(pages=3,pairs=pairs),guard=dict(pairs=deepcopy(pairs)))
    a=review(b'pdf',r)
    assert a['remaining']==[2,3] and a['proposed_ranges'] is None
    a['choices']['2']=1
    assert review(b'pdf',r,a)['proposed_ranges'] is None
    a['choices']['3']=0
    b=review(b'pdf',r,a)
    assert b['proposed_ranges']==[[1,1],[2,3]] and not b['automatic_registration']
    with pytest.raises(ValueError):
        review(b'other',r,a)
    with pytest.raises(ValueError):
        review(b'pdf',dict(r,model=1),a)
    for choices in [{'2':True},{'4':1},{'2':2}]:
        with pytest.raises(ValueError):
            review(b'pdf',r,dict(a,choices=choices))

def test_rebuild():
    for k,v in build().items():
        assert (R/k).read_bytes()==v.encode('utf8')

def test_freeze():
    from stage71.train import train,records,torch
    torch.set_num_threads(1)
    data=list(records())
    assert {tag for tag,_,_,_ in data}=={'69','70'}
    model=train(data,None)
    assert model['bias']==pytest.approx(MODEL['bias'],abs=1e-5)
    for k,c in model['coefficients'].items():
        assert c==pytest.approx(MODEL['coefficients'][k],abs=1e-5)
