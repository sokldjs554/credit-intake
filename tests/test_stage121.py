from pathlib import Path
import json
import pytest
from stage121 import plan,policy,vlm
from stage121.frontier import sweep


def test_frozen():
    s=plan.spec()
    assert len(s['issuers'])==7 and len(s['docs'])==19
    assert len(list(vlm.cases()))==49
    assert len(list(plan.jobs()))==32
    assert len({p for d in s['docs'].values() for p in d['pixels']})==56
    assert all(d['max_prior']<.94 for d in s['docs'].values())


def test_no_family_mixing():
    folds={}
    for line in (plan.R/'development.jsonl').read_text().splitlines():
        r=json.loads(line)
        assert r['source']!='121'
        assert folds.setdefault(r['group'],r['fold'])==r['fold']
    assert not set(folds)&set(plan.spec()['issuers'][:5])


def row(i):
    return dict(packet=1,condition='original',right=i+2,protected=False,mandatory=False,
        alert=True,urgent=False,automatic_registration=False,proposal=0,split=0,old=0,
        in_notice=False,vit=0,p121=.001,veto=False,conflict=False,disagree=False,truth=0)


@pytest.mark.parametrize('lock',['protected','mandatory','veto','conflict','disagree','prior_change'])
def test_critical_review(lock):
    a=row(0)
    if lock=='prior_change':a['old']=1
    else:a[lock]=True
    b=policy.assess([a],.8,.1,.5)[0]
    assert b['alert121'] and b['waiting121'] and not b['urgent121']
    assert sweep([b])['20']['ignored_locked']==1


def test_alerts_and_priority_are_distinct():
    a=[dict(row(i),p121=.55) for i in range(9)]
    z=policy.assess(a,.8,.1,.5)
    assert sum(x['urgent121'] for x in z)==1
    assert sum(x['waiting121'] for x in z)==8
    assert all(x['alert121'] for x in z)


def test_hold_not_overwritten_by_weak_vote():
    a=dict(adapted_top=['A','A'],ridge=[-.8,-.44])
    assert vlm.resolve(a) is None
    assert vlm.resolve(dict(a,ridge=[-.8,.7])) is None
    assert vlm.resolve(dict(a,ridge=[-.45,-.67]))==0
    assert vlm.resolve(dict(a,adapted_top=['A','B'],ridge=[-.9,-.8]))==1


def test_counterfactual_fails_closed():
    assert policy.assess([row(0)],.85,.1,.45)[0]['removed121']
    assert policy.assess([dict(row(0),p121=.97)],.85,.1,.45)[0]['alert121']
    with pytest.raises(ValueError):policy.assess([dict(row(0),p121=float('nan'))],.85,.1,.45)
    with pytest.raises(ValueError):policy.predict([0])


def test_start_correction_needs_support_and_stays_visible():
    a=dict(row(0),alert=False,p121=.9)
    b=dict(row(1),alert=False,p121=.9,vit=1)
    c=dict(row(2),alert=False,p121=.1,proposal=1,old=1,split=1,in_notice=True)
    trial=policy.assess([a,b,c],.65,.15,.40)
    assert [r['decision121'] for r in trial]==[0,1,0]
    assert all(x['alert121'] and x['waiting121'] for x in trial)
    assert not any(x['automatic_registration'] for x in trial)


def test_disagreeing_vit_blocks_release():
    assert policy.assess([dict(row(0),vit=1)],.65,.15,.40)[0]['alert121']


def test_original_cases_are_not_augmented_records():
    from stage121.audit import evaluate
    report,rows,_=evaluate(plan.R)
    assert report['condition']['original']['n']==49
    assert report['condition']['original']['docs']==19
    assert all(x['alert121'] for x in rows if x['changed121'] or x['locked121'])
    assert all(x['alert121']==(x['waiting121'] or x['urgent121']) for x in rows)
    assert report['all']['decision121']['outside']==report['budget_counterfactual']['20']['missed']
