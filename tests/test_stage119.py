from copy import deepcopy
import json
import pytest
from stage119 import plan,policy,audit,anchors,vlm_score


def test_no_repeated_inputs():
    s=plan.spec()
    all_jobs=list(plan.jobs())
    assert len(all_jobs)==50
    assert len(s['docs'])==48
    assert sum(sum(t['docs'][k]['pages'] for k in g)-1 for _,i,t,g in all_jobs)==320
    for v,i,t,g in all_jobs:
        original=s['packets'][i-1]
        assert sorted(g)==sorted(original)
        assert g==(original[1:]+original[:1] if v=='reordered' else original)
        assert len(set(g))==len(g)


def test_no_contaminated_pages():
    import importlib
    def pixels(s):
        return [p for d in s['docs'].values() for p in d['pixels']]
    s=plan.spec()
    test=pixels(s)
    assert len(test)==len(set(test))==74
    log=json.loads((plan.R/'training.json').read_bytes())
    for k in log['train']+log['selection']:
        assert not set(test).intersection(pixels(importlib.import_module('stage'+k+'.plan').spec()))


def test_training_record():
    d=json.loads((plan.R/'training.json').read_bytes())
    assert d['selected']==min(d['epochs'],key=lambda r:r['dev'])
    assert d['selected']['delta_norm']>0
    assert set(d['train']).isdisjoint(d['selection'])


def first():
    return next(audit.aligned('117',plan.R/'dev117'))[4:]


def test_prior_flags_protected_and_20_percent():
    signals,row,prior=first()
    for x in prior:
        x.update(protected=True,mandatory=True,before_flag=True)
    out=policy.route(signals,row,prior)
    assert all(r['flag'] and not r['release'] and not r['automatic_registration'] for r in out)
    assert sum(r['priority'] for r in out)==len(prior)//5


def test_bad_data_rejected():
    signals,row,prior=first()
    with pytest.raises(ValueError):policy.route(signals[:-1],row,prior)
    with pytest.raises(ValueError):policy.route(signals,row,prior[::-1])
    signals[0]['prob']=float('nan')
    with pytest.raises(ValueError):policy.route(signals,row,prior)


def test_prediction_independent_of_target():
    signals,row,prior=first()
    out=policy.route(signals,row,prior)
    r=deepcopy(row)
    r.update(truth=[1]*len(signals),issuer='other',group='original-copy')
    assert out==policy.route(signals,r,prior)


def test_require_changed_serial():
    left=anchors.describe('[별지 제1호] 신청서')
    assert not anchors.pair(left,left)['serial']
    assert anchors.pair(left,anchors.describe('서식 2'))['serial']
    assert anchors.describe('(뒷면)')['inside']
    assert not anchors.describe('')['title']


def test_unconstrained_response_required():
    v=dict(a=2.,b=0.,top='A')
    a=dict(a=0.,b=2.,top='B')
    assert vlm_score.decode([v,a])==(1,1,1,1)
    assert vlm_score.decode([a,v])==(0,0,0,0)
    assert vlm_score.decode([v,dict(a,top='YES')])==(None,None,None,None)
    assert vlm_score.decode([v,dict(v,a=3.25)])[-1] is None
    with pytest.raises(ValueError):vlm_score.decode([v,dict(a,a=float('inf'))])


def test_final_audit():
    d=plan.R/'final'
    edges,docs=audit.audit('119',d)
    assert len(edges)==320 and len(docs)==240
    assert sum(x['truth'] for x in edges)==190
    assert all(not x['automatic_registration'] for x in edges)
    assert all(x['flag'] for x in edges if x['protected'] or x['split']!=x['old'])
    assert all(x['priority'] for x in edges if x['old_priority'] and x['flag'])
    audit.report('119',d)


def test_prediction_on_a_real_input_is_not_a_hardcoded_title():
    d=plan.R/'final'
    data=list(audit.aligned('119',d))
    inputs=next((v,row,prior) for cond,i,s,g,v,row,prior in data if i==10 and cond=='original')
    with_net=policy.route(*inputs)
    control=policy.route(*inputs,transfer=False)
    assert [x['right'] for x,c in zip(with_net,control) if x['split']!=c['split']]==[5,7]
    assert all(x['flag'] for x in with_net if x['split']!=x['old'])


def test_no_unprotected_review_loss():
    for name in ['117','118','119']:
        d=plan.R/('final' if name=='119' else 'dev'+name)
        edges,_=audit.audit(name,d)
        for x in edges:
            if x['release']:
                assert x['before_flag'] and not x['flag'] and x['old']==x['split']
                assert not x['protected'] and not x['conflict'] and x['risk']<.2
