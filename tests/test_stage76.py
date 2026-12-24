import copy
import json
import numpy as np
import pytest
from audit76 import R, rows, development, check
from stage76.plan import spec, jobs
from stage76.reader import Reader, Pool
from stage76.budget import triage
from stage76.policy import revise, number
from stage76.engine import export
from stage72.blind import record,compare


@pytest.fixture(scope='module')
def dev():
    return development()[0]


@pytest.fixture()
def skew(dev):
    return copy.deepcopy(next(r for r in dev if r['group']=='skew' and r['packet']==5))


def test_scope():
    s=spec()
    apps=[d for d in s['docs'].values() if d['kind']=='application' and d['pages']>1]
    assert len(apps)==6 and len({d['issuer'] for d in apps})==4
    assert len(s['docs'])==57 and len(list(jobs()))==66
    assert all(d['source']!='C066' for d in s['docs'].values())


@pytest.mark.parametrize('view',['jpeg','low','skew'])
def test_missing_start(dev,view):
    r=next(r for r in dev if r['group']==view and r['packet']==5)
    b=revise(r)[2]
    assert r['prior75'][2]['split']==0 and b['split']==1
    assert b['reason']=='next_form' and b['review'] and b['decision'] is None


@pytest.mark.parametrize('name,key',[('markers','back'),('evidence','back'),('evidence','conflict'),
    ('evidence','reference'),('signals74','chapter'),('topics','section'),
    ('topics','budget'),('markers','subform')])
def test_vetoes(skew,name,key):
    skew[name][3][key]=True
    b=revise(skew)[2]
    assert b['split']==0 and b['review']


def test_duplicate(skew):
    skew['evidence'][4]['number']=5
    assert revise(skew)[2]['split']==0


def test_nonconsecutive(skew):
    skew['evidence'][3]['number']=45
    b=revise(skew)[2]
    assert b['split']==0 and b['review'] and 'check_sequence' in b['flags']


def test_subcode():
    assert number(dict(conflict=False,number=0),dict(code='서식2-3'))==0
    assert number(dict(conflict=True,number=2),dict(code='서식2'))==0


def test_old_proposals_immutable(skew):
    before=copy.deepcopy(skew)
    revise(skew)
    assert before==skew
    skew['new'][2]['decision']=1
    with pytest.raises(ValueError):
        check(skew)


def test_budget():
    batch=[a for a in rows(R/'output.jsonl') if a['group']=='original']
    q=triage(batch)
    assert q['edges']==63 and q['capacity']==12
    assert len(q['review_now'])<=q['capacity'] and not q['automatic_registration']
    assert all(a['decision'] is None for a in q['waiting']+q['review_now'])


def test_bad_input():
    with Reader(force_cli=True) as engine:
        assert engine.backend=='cli'
        for x in [np.zeros((0,1),np.uint8),np.zeros((2,3)),np.zeros((2,2,2),np.uint8)]:
            with pytest.raises(ValueError):
                engine.code(x)


def test_no_jobs():
    with Pool() as pool:
        assert list(pool.recognize([]))==[]
    assert all(r.api is None for r in pool.readers)


def test_manual_contract(skew):
    pdf=b'%PDF-local-test'
    answer=export(pdf,dict(skew,backend='test'))
    assert answer['guard']==answer['old']
    assert 4 in compare(pdf,record(pdf,[1,1,1,1,2,1,1,1,1]),answer)['marked']
