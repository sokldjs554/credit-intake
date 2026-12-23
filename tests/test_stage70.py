import pytest
from audit70 import R,build,rows,checks,rank_set,development,analyze
from stage70.plan import spec,jobs
from stage70.policy import decide

def test_disjoint():
    s=spec()
    assert len(set(s['issuers']))==23
    assert len(s['docs'])==121
    pixels=[p for d in s['docs'].values() for p in d['pixels']]
    assert len(set(pixels))==len(pixels)==185
    assert max(d['max_prior'] for d in s['docs'].values())<.94

def test_targets():
    from stage70.train import targets
    d=[dict(kind='application',pages=3),dict(kind='other',pages=2),dict(kind='application',pages=1)]
    assert targets(d).tolist()==[[0,1],[0,1],[1,0],[0,0],[1,0]]

def test_verified_frozen_scores():
    from stage70.engine import scores
    from stage70.train import load
    import torch
    torch.set_num_threads(1)
    nets={m:load(R/(m+'.pt')) for m in ('native','native_plain','scan','scan_plain')}
    for r in rows(R/'output.jsonl'):
        for k,v in scores(r,r['visual'],nets).items():
            assert r[k]==v

def test_marker_cannot_be_removed():
    for r in rows(R/'output.jsonl'):
        checks(r)
        for z,o,e in zip(r['z'],r['layout'],r['guard'],strict=True):
            if o['review'] or o['split']!=e['split'] or e['split']!=int(z>=0):
                assert e['review'] and e['decision'] is None

@pytest.mark.parametrize('mode',['invalid','mismatch','bypass','short'])
def test_reject_bad_output(mode):
    r=rows(R/'output.jsonl')[0]
    if mode=='invalid':
        r['scores'][0][0]=float('nan')
    elif mode=='mismatch':
        r['mode']='scan'
    elif mode=='bypass':
        r['guard'][0]['decision']=99
    else:
        r['scores'].pop()
    with pytest.raises(ValueError):
        checks(r)

def test_rank_blind():
    q=[dict(y=j%2,z=0,guard=dict(review=True,priority=j)) for j in range(6)]
    assert rank_set(q,'guard',2)==rank_set([dict(e,y=0) for e in q],'guard',2)=={4,5}
    with pytest.raises(ValueError):
        rank_set(q,'guard',7)

def test_prior_regressions():
    d=development()
    for v,i,j in [('original',6,2),('original',6,13),('jpeg',12,9),('skew',7,7)]:
        row=next(e for e in analyze(d[v])[2] if e['packet']==i and e['right']==j)
        assert row['layout']!=row['y']
        if v=='original':
            assert row['guard']==row['y']==row['raw']
        else:
            assert row['layout_flag']==0 and row['guard_flag']==1 and row['decision'] is None

def test_traces_account():
    for v,packets in development().items():
        counts,limits,*_=analyze(packets)
        raw=counts[0]
        for r in counts:
            assert r['fn']+r['fp']==raw['fn']+raw['fp']+r['lost']-r['fixed']
        for t in limits:
            assert t['unmarked']<=t['edges']-t['review']

def test_one_page():
    assert decide(dict(ocr=0,mode='native',scores=[],z=[],h=[],ctx=[],layout=[]))==[]

def test_rebuild():
    for k,v in build().items():
        assert (R/k).read_bytes()==v.encode()

def test_local_repeat(tmp_path,monkeypatch):
    from stage70 import manual
    monkeypatch.setattr(manual,'packet',lambda *args:b'%PDF-1')
    f=manual.prepare(tmp_path,1,'original')
    assert manual.prepare(tmp_path,1,'original')==f
    f.write_bytes(b'changed')
    with pytest.raises(ValueError):
        manual.prepare(tmp_path,1,'original')
    assert f.read_bytes()==b'changed'

@pytest.mark.parametrize('cap',[0,32,100])
def test_waiting_is_not_release(cap):
    from stage70.queue import schedule
    s=[r for r in rows(R/'output.jsonl') if r['group']=='jpeg']
    out=schedule(s,cap)
    assert len(out)==sum(e['review'] for r in s for e in r['guard'])
    assert sum(e['status']=='review_now' for e in out)==min(cap,len(out))
    assert all(e['decision'] is None and 'y' not in e for e in out)
    assert len({(e['packet'],e['right']) for e in out})==len(out)

def test_queue_rejects_bad_state():
    from stage70.queue import schedule
    r=rows(R/'output.jsonl')[0]
    with pytest.raises(ValueError):
        schedule([r,r],0)
    with pytest.raises(ValueError):
        schedule([r],-1)
    r['guard'][-1].update(review=False,decision=1)
    with pytest.raises(ValueError):
        schedule([r],1)
