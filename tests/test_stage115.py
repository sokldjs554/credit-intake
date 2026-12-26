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


def proposal():
    return dict(packet=1,right=2,old=0,split=0,before_flag=False,protected=False,flag=False,
                release=False,risk=.19,low=.05,high=.08,automatic_registration=False)


def test_visual_recovers_outside_prior_queue():
    from stage116.policy import combine
    x=proposal()
    scores={(1,2):dict(vmin=.93,v=.96,vmax=.99,cover=.8,end=.9)}
    y=combine([x],scores)[1,2]
    assert y['split']==1 and y['flag'] and y['overflow'] and not y['automatic_registration']
    scores[1,2]['end']=.4
    y=combine([x],scores)[1,2]
    assert y['flag'] and y['split']==0


def test_visual_preserves_review_on_join():
    from stage116.policy import combine
    x=dict(proposal(),old=1,split=1,before_flag=True,flag=True)
    z={(1,2):dict(vmin=0,v=.05,vmax=.08,cover=.11,end=.23)}
    y=combine([x],z)[1,2]
    assert y['split']==0 and y['flag'] and y['reason']=='visual_link'


def test_visual_veto_release():
    from stage116.policy import combine
    x=dict(proposal(),before_flag=True,release=True)
    z={(1,2):dict(vmin=.78,v=.8,vmax=.9,cover=.5,end=.4)}
    y=combine([x],z)[1,2]
    assert not y['release'] and y['flag']
    with pytest.raises(ValueError):
        combine([x,x],z)
    with pytest.raises(ValueError):
        combine([x],{(1,2):dict(z[1,2],cover=float('nan'))})


def test_trained_weights():
    assert len(visual.load())==3
    assert len(model.load())==5


def test_period_detection_requires_contrast():
    from stage117.policy import recurring
    assert recurring([.1,.9,.1,.6,.1])=={3,5}
    assert recurring([.1,.9,.1])==set()
    assert recurring([.1,.9,.1,.6,.1,.2])==set()
    assert recurring([.1,.9,.3,.6,.1])==set()
    assert recurring([.9]*11)==set()


def test_internal_preview_guards_aggressive_restart():
    from stage117.policy import combine
    row=dict(packet=1,safe=[dict(start=.05)],h=[dict(preview=True,continued=False,back=False)])
    y=combine([proposal()],{(1,2):dict(vmin=.95,v=.97,vmax=.99,cover=.9,end=.8)},[row])[1,2]
    assert y['split']==0 and y['flag'] and y['reason']=='continuation_guard'


def test_no_return_to_implicit_splits():
    from stage117.policy import combine
    rows=[dict(proposal(),right=i) for i in range(2,7)]
    signals=[.1,.9,.1,.6,.1]
    z={(1,i):dict(vmin=p,v=p,vmax=p,cover=.45,end=.45) for i,p in enumerate(signals,2)}
    row=dict(packet=1,safe=[dict(start=.3)]*5,h=[dict(preview=False,continued=False,back=False)]*5)
    linked=combine(rows,z,[row])
    changes=[x for x in linked.values() if x['split']!=x['old']]
    assert len(changes)==2 and all(x['flag'] and not x['automatic_registration'] for x in changes)
    assert sum(x['overflow'] for x in changes)==1


def test_observed_repairs():
    for p,right,expected in [(2,5,1),(3,3,0)]:
        record=json.loads((visual.R/f'example{p}.json').read_bytes())
        edge=record['boundaries'][right-2]
        assert edge['flag'] and edge['old']!=edge['split']==expected


def test_unseen_plan_disjoint():
    from stage117 import plan as final
    pixels=lambda m:{v for d in m.spec()['docs'].values() for v in d['pixels']}
    assert not pixels(final).intersection(pixels(followup)|pixels(plan))


def test_context_padding_does_not_change_prediction():
    import torch
    from stage118.sequence import load
    x=torch.zeros(2,5,86)
    x[1,2:]=100.
    with torch.inference_mode():
        for m in load():
            assert torch.allclose(m(x,[5,2])[1,:2],m(x[1:,:2],[2])[0],atol=1e-5)


def test_context_keeps_conflict_in_review():
    from stage118.policy import combine
    row=dict(packet=1,safe=[dict(start=.5)],h=[dict(preview=False,continued=False,back=False)])
    z={(1,2):dict(vmin=.95,v=.97,vmax=.99,cover=.9,end=.8)}
    x=combine([proposal()],z,[row],{(1,2):[.9]*3})[1,2]
    assert x['split']==1 and x['flag'] and x['overflow'] and not x['release']
    for q in ({},{(1,2):[.1,.2]},{(1,2):[0.,.1,float('nan')]}):
        with pytest.raises(ValueError):
            combine([proposal()],z,[row],q)


def test_context_frozen_review_invariants():
    import csv
    from stage118 import plan as last
    with (last.R/'new/boundaries.csv').open(encoding='utf-8-sig') as f:
        rows=list(csv.DictReader(f))
    assert sum(r['mode']=='single' for r in rows)==156
    for r in rows:
        assert r['automatic_registration']=='False'
        if r['old']!=r['split'] or r['protected']=='True' or r['net']!=r['old']:
            assert r['flag']=='True' and r['release']=='False'
        if r['release']=='True':
            assert r['flag']=='False' and r['before_flag']=='True'


def test_release_does_not_use_development_improvement():
    from stage118.decision import decision, R
    d=decision()
    assert d==json.loads((R/'decision.json').read_bytes())
    assert d['evaluation']['removed_errors'] and d['decision']=='keep_previous'
    assert not d['automatic_registration']
