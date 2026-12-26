from copy import deepcopy
import json

import pytest
import torch

from stage115 import model, plan, policy
from stage115.vision import parse
from stage116 import visual, plan as followup


def inputs():
    return [
        dict(split=1,rollback=False,reason='low_risk',old_flag=True,flag=True,mandatory=False,
             risk=.05,automatic_registration=False),
        dict(start=.94,flags=[]),
        dict(repeat=False,back=False,continued=False,section=False,prev_title=False,plan=False,
             heading=True,title=True,number=True,signed=False,close=False,empty=False),
        dict(reverse=False,sparse=False),dict(context=.9,single=.9),(.92,.87,.97)
    ]


def test_unanimous_release():
    x=policy.decide(*inputs())
    assert x['release'] and not x['flag'] and x['split']==1


@pytest.mark.parametrize('idx,k,val',[(0,'mandatory',True),(0,'risk',.2),(3,'sparse',True),
                                      (2,'empty',True),(4,'single',.5),(0,'rollback',True)])
def test_protection(idx,k,val):
    args=inputs()
    args[idx][k]=val
    assert policy.decide(*args)['flag']


def test_untrusted_output():
    args=inputs()
    args[5]=(.99,.98,float('nan'))
    with pytest.raises(ValueError):
        policy.decide(*args)


def test_new_decision_never_hidden():
    x,b,h,p,w,s=inputs()
    x.update(split=0,flag=False,risk=.7)
    b['flags']=['independent_title']
    result=policy.decide(x,b,h,p,w,s)
    assert result['split']==1 and result['flag']
    h['plan']=True
    assert policy.decide(x,b,h,p,w,s)['split']==0


def test_alignment():
    with pytest.raises(ValueError):
        policy.apply([dict(packet=1,safe=[{}])],[],{})


@pytest.mark.parametrize('raw,expect',[('A',1),(' B\n',0),('true',None),('A or B',None),('',None)])
def test_strict(raw,expect):
    assert parse(raw)==expect


def test_no_gold_or_issuer_features():
    row=json.loads((model.R/'new/trace.jsonl').read_text().splitlines()[0])
    changed=deepcopy(row)
    changed.update(packet=999,group='other',truth=[0],issuer='other')
    assert model.features(row,0)==model.features(changed,0)
    changed['visual'][1]['ink'][0]=float('nan')
    with pytest.raises(ValueError):
        model.features(changed,0)


def test_gradient():
    m=model.BoundaryNet()
    x=torch.randn(6,86)
    z=m(x)
    z.sum().backward()
    assert z.shape==(6,) and m.page[0].weight.grad.abs().sum()>0


def test_visual_pair_links():
    idx=visual.indices(4)
    assert idx.tolist()==[[0,1,0],[1,2,0],[2,3,0]]
    m=visual.Restart()
    z,a,b=m(torch.rand(4,1,96,72),idx)
    assert z.shape==a.shape==b.shape==(3,)
    z.sum().backward()
    assert m.encoder[0].weight.grad.abs().sum()>0


def test_unseen():
    a,b=plan.spec(),followup.spec()
    assert not set(a['issuers']).intersection(b['issuers'])
    assert not ({p for d in a['docs'].values() for p in d['pixels']} &
                {p for d in b['docs'].values() for p in d['pixels']})
