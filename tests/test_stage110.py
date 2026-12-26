from copy import deepcopy
import json
import pytest
from stage110.policy import schedule,conflict
from stage110.audit import R,DEV,compute,paths,read
from stage110.bias import calibration,vector,decision
from stage110.inspect_pdf import preserve_single
from stage110.plan import spec


def example():
    root=R.parent/'105/external'
    batch=[x for x in read(root/'trace.jsonl') if x['group']=='jpeg']
    items=read(root/'decisions.jsonl')[2]['rows']
    row=next(x for x in batch if x['packet']==3)
    trace=next(x for x in items if x['packet']==3 and x['right']==9)
    return batch,items,row,trace


def test_sparse_override_keeps_warning():
    batch,items,r,x=example()
    assert r['prior78'][7]['split']==0 and r['safe'][7]['split']==1
    assert conflict(r,7,x)
    fixed=next(z for z in schedule(batch,items) if z['rollback'])
    assert fixed['split']==0 and fixed['flag'] and fixed['mandatory']
    assert fixed['automatic_registration'] is False
    assert x['after']==1


@pytest.mark.parametrize('field',['form','serial','signed','title','strict_number','number'])
def test_block_rollback_on_independent_anchor(field):
    _,_,r,x=example()
    if field in ('form','serial','signed'):
        r['signs'][8][field]=True
    else:
        r['h'][7][field]=True
    assert not conflict(r,7,x)


@pytest.mark.parametrize('case',['evidence','guard','score','prior','review','sparse'])
def test_guard_limits(case):
    _,_,r,x=example()
    if case=='evidence': x['evidence']='legal_form'
    if case=='guard': r['safe'][7]['reason']='keep'
    if case=='score': r['safe'][7]['start']=.15
    if case=='prior': r['prior78'][7]['split']=1
    if case=='review': x['review']=False
    if case=='sparse': r['signs'][8]['sparse']=False
    assert not conflict(r,7,x)


def test_overflow_not_suppressed():
    batch,items,_,_=example()
    for x in items:
        x.update(risk=.95,review=True,rank=x['right'])
    result=schedule(batch,items)
    assert all(x['flag'] for x in result)
    assert sum(x['overflow'] for x in result)==len(items)-len(items)//5


@pytest.mark.parametrize('case',['duplicate','nan','missing','unsafe','mixed'])
def test_corrupted_queue(case):
    batch,items,_,_=example()
    if case=='duplicate': items[-1]=items[0]
    if case=='nan': items[0]['risk']=float('nan')
    if case=='missing': items.pop()
    if case=='unsafe': items[0]['automatic_registration']=True
    if case=='mixed': batch[0]['group']='original'
    with pytest.raises(ValueError):
        schedule(batch,items)


def test_single_does_not_erase_warnings():
    batch,items,_,_=example()
    s=schedule(batch,items)
    before=deepcopy(s)
    guard=preserve_single(s)
    assert before==s and all(x['flag'] or not x['old_flag'] for x in guard)
    assert any(x['flag'] and not x['experimental_flag'] for x in guard)


def test_filter_history_and_transfer():
    data=spec()
    docs=list(data['docs'].values())
    assert len({p for d in docs for p in d['pixels']})==25
    assert max(d['max_prior'] for d in docs)<.94
    ext,rows,_=compute('external',R/'external')
    assert not any('한국은행' in x['issuer'] for x in rows)
    assert ext['total']['edges']==92
    assert ext['total']['wrong_before']-ext['total']['wrong']==ext['total']['fixed']-ext['total']['lost']


def test_bias_missing_tokens_do_not_vote():
    a={'first':[('Yes',.86)],'finite':True,'pixels':'same'}
    b=dict(a,mode='reverse')
    assert vector(a,b) is None
    fit=calibration()
    assert decision(fit['model'],None)=='UNKNOWN'
    assert decision(fit['model'],fit['model']['midpoint'])=='UNKNOWN'
    with pytest.raises(ValueError):
        vector(a,dict(b,pixels='changed'))
