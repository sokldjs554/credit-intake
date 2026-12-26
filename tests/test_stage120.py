from copy import deepcopy
import pytest
from stage120 import plan,vlm,risk
from stage120.data import batches
from stage120.challenge import guard


def test_locked_rotation():
    jobs=list(plan.jobs())
    assert len(jobs)==58
    assert len(set(p for d in plan.spec()['docs'].values() for p in d['pixels']))==62
    for v,i,s,g in jobs:
        a=s['packets'][i-1]
        assert g==(a[1:]+a[:1] if v=='reordered' else a)


def test_prompt_swap():
    assert vlm.decide({'base_top':['A','B']},'base_top')==(1,1,1)
    assert vlm.decide({'base_top':['A','A']},'base_top')==(1,0,None)
    assert vlm.decide({'base_top':['other','A']},'base_top')==(None,0,None)
    assert vlm.decide({'raw':[[1,1],[1,0]]},'raw')[2] is None
    assert vlm.decide({'raw':[[0,1],[1,0]]},'raw')[2]==0
    assert vlm.decide({'ridge':[1.,-1.]},'ridge')[2] is None
    with pytest.raises(ValueError):vlm.decide({'raw':[[float('nan'),0],[0,1]]},'raw')


def test_no_drop_or_reorder():
    for _,_,_,_,args in batches('119'):
        before=deepcopy(args)
        rows=risk.review(*args)
        assert args==before
        assert sum(r['priority120'] for r in rows)<=len(rows)//5
        for r,x in zip(rows,args[0],strict=True):
            assert r['split']==x['split']
            assert not r['automatic_registration']
            assert r['flag120']==(r['priority120'] or r['overflow120'])
            if r['mandatory'] or r['protected'] or r['conflict'] or r['old']!=r['split']:
                assert r['flag120'] and not r['removed']


@pytest.mark.parametrize('reason',['mandatory','protected','conflict','modified'])
def test_conflicts_even_at_low_risk(reason):
    _,_,_,_,args=next(batches('119'))
    r=args[0][0]
    r.update(flag=True,conflict=False,protected=False,old=r['split'])
    args[2][0]['mandatory']=False
    fit=dict(weights=[-30.]+[0.]*23,threshold=.1,rerank=False)
    assert risk.review(*args,fit)[0]['removed']
    if reason=='mandatory':args[2][0]['mandatory']=True
    elif reason=='modified':r['old']=1-r['split']
    else:r[reason]=True
    assert risk.review(*args,fit)[0]['flag120']
    args[1][0][0]=float('nan')
    with pytest.raises(ValueError):risk.review(*args,fit)


def test_veto_keeps_alert():
    x=risk.review(*next(batches('119'))[-1])[0]
    x.update(reason='visual_restart',vit_prob=.3,old=0,split=1)
    y=guard([x])[0]
    assert y['proposal']==0 and y['alert'] and not y['urgent']
    x['reason']='number'
    assert guard([x])[0]['proposal']==1


def test_last_block_cls_matches_full():
    import torch
    from stage120.vit import Block
    x=torch.randn(2,11,192)
    block=Block()
    assert torch.allclose(block(x)[:,:1],block(x,True),atol=1e-5)
    block(x,True).square().mean().backward()
    assert block.attn.qkv.weight.grad.abs().sum()>0


def test_lora_cache_matches_matrix():
    import torch
    from stage120.lora import Adapter,objective,logits
    m=Adapter(6,5,2)
    d=dict(x=torch.randn(4,2,6),h=torch.randn(4,2,5),eps=1.e-6,norm=torch.ones(5),head=torch.randn(2,5))
    assert torch.equal(logits(d,m),logits(d))
    objective(logits(d,m),torch.tensor([0.,0.,1.,1.])).backward()
    assert m.B.weight.grad.abs().sum()>0
    with torch.no_grad():m.B.weight.normal_()
    assert torch.allclose(m(d['x']),d['x']@(m.B.weight@m.A.weight).T,atol=1e-5)


def test_second_panel_disjoint_and_index():
    from stage120b import plan as extra
    a,b=plan.spec(),extra.spec()
    assert len(set(b['fresh']))==6 and set(b['fresh']).isdisjoint(a['issuers'])
    assert not {h for x in a['docs'].values() for h in x['pixels']}.intersection(
        h for x in b['docs'].values() for h in x['pixels'])
    assert len(list(extra.jobs()))==51
    assert sum(len(s['packets'][i-1]) for v,i,s,g in extra.jobs() if v=='original')==30


def test_separate_cut_and_review():
    x=risk.review(*next(batches('119'))[-1])[0]
    x.update(reason='keep',old=0,split=0,prob=.95,start=.81,end=.72,vit_prob=.5,flag120=False,priority120=False)
    y=guard([x])[0]
    assert y['alert'] and y['disagree'] and y['proposal']==0
    assert not y['automatic_registration'] and not y['urgent']


def test_replay_confirmed_tables():
    from stage120 import audit,challenge
    a=audit.report()
    b=challenge.run()
    assert a['all']['n']==245 and b['all']['n']==278
    for data in (a['all'],b['all']):
        assert data['split']['over']+data['split']['miss']==data['split']['errors']
