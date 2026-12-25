from copy import deepcopy
import pytest
import numpy as np
from audit78 import development,check,ablate,MODEL,PARAMS
from stage78.plan import spec,jobs
from stage78.policy import revise,probabilities,title_vector
from stage78.budget import triage
from stage78.queue import schedule
from stage78.header import describe
from stage78.engine import export


@pytest.fixture(scope='module')
def dev():
    return {(r['group'],r['packet']):r for r in development('77')[0]}


@pytest.fixture
def target(dev):
    return deepcopy(dev['jpeg',9])


def test_scope():
    s=spec()
    assert len(s['docs'])==39 and len(list(jobs()))==60
    assert len(set(s['issuers']))==10
    assert not any(d['source']=='P037' for d in s['docs'].values())


@pytest.mark.parametrize('i,j,rank',[(6,5,12),(9,2,11)])
def test_retrieve(dev,i,j,rank):
    items=[r for (v,k),r in dev.items() if v=='jpeg']
    budget=triage(items)
    entry=budget['review_now'][rank-1]
    assert (entry['packet'],entry['right'])==(i,j)
    assert budget['capacity']==13 and not budget['automatic_registration']
    assert entry['decision'] is None and entry['proposal']==0


@pytest.mark.parametrize('name',['rank_only','title_only','risk_only'])
def test_rank_only_preserves_proposals(dev,name):
    for r in dev.values():
        for a,b in zip(ablate(r,name),r['prior77'],strict=True):
            assert dict(a,priority=b['priority'])==b


def test_keep_review(target):
    target['heads'][0]['title']=.999
    a=revise(target,PARAMS)[0]
    assert a['split']==1 and a['review'] and a['decision'] is None


@pytest.mark.parametrize('family,key',[
    ('evidence','back'),('evidence','conflict'),('evidence','reference'),
    ('markers','subform'),('markers','back'),('topics','budget'),
    ('signals74','chapter'),('context','trigger'),('regions','code')])
def test_veto(target,family,key):
    target['heads'][0]['title']=.999
    target[family][1][key]=True
    assert revise(target,PARAMS)[0]['split']==0


def test_identity_features_absent(target):
    before=probabilities(target,MODEL)
    target.update(packet=100,group='invented',issuer='different',truth=[1]*20)
    assert probabilities(target,MODEL)==before
    assert 'issuer' not in title_vector(target,0)


def test_no_mutation_and_export(target):
    original=deepcopy(target)
    check(target)
    result=export(b'TEST',target)
    assert target==original
    assert result['baseline']=='77' and result['guard']['pairs'][0]['review']
    assert not result['new']['automatic_registration']


def test_tamper(target):
    target['heads'][0]['risk']+=.01
    with pytest.raises(ValueError):
        check(target)


def test_invalid_visual(target):
    target['ink'][1][0]=float('nan')
    with pytest.raises(ValueError):
        check(target)


def test_empty_header():
    assert describe(np.full((170,700),255,np.uint8))==[0]*20


def test_no_capacity_release(dev):
    batch=[r for (v,i),r in dev.items() if v=='jpeg']
    q=schedule(batch,0)
    assert len(q)>0 and all(x['status']=='waiting' and x['decision'] is None for x in q)


def test_omitted_review(target):
    target['new'][0].update(flags=[],review=False,decision=0)
    with pytest.raises(ValueError):
        schedule([target],5)
