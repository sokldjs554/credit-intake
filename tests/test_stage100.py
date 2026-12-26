from copy import deepcopy
import json
import pytest
from stage100 import plan
from stage100.audit import R, read, audit, outputs, old
from stage100.policy import key, select, route, apply_votes
from stage100.vision import parse
from stage100.ranker import load
from stage95.risk import load as previous


def test_no_prior_org_or_page():
    frozen=plan.spec()
    assert not set(frozen['issuers']) & set(old.spec()['issuers'])
    def pages(s):
        return {p for d in s['docs'].values() for p in d['pixels']}
    assert len(pages(frozen))==44
    assert not pages(frozen) & pages(old.spec())
    assert max(d['max_prior'] for d in frozen['docs'].values())<.94


@pytest.mark.parametrize('raw,category',[('START','valid'),(' CONTINUE\n','valid'),
                                         (' UNKNOWN','explicit'),('','empty'),
                                         ('!!!!!','format'),('START?','format')])
def test_parser(raw,category):
    a,why=parse(raw)
    assert why==category
    if category!='valid':
        assert a=='UNKNOWN'


def test_recovery_and_budget():
    r,rows,_=audit(R.parent/'96/proposals.jsonl',old)
    orig=[x for x in rows if x['condition']=='original']
    missed=next(x for x in orig if key(x)==(11,9))
    assert missed['prior95']==50 and missed['original']==20
    assert missed['rank']==2 and (11,9) in select(orig,2)
    assert missed['error']==1 and missed['shortlist']
    assert r['total']['outside']['rank']==0
    assert select(orig,0)==[]
    with pytest.raises(ValueError):
        select(orig,-1)


def test_every_frozen_rank_and_proposal():
    model,prior=load(),previous()
    for folder,name in [(R,'trace'),(R.parent/'96','dev')]:
        packets=read(folder/(name+'.jsonl'))
        for batch in read(folder/'proposals.jsonl'):
            observed=[x for x in packets if x['group']==batch['group']]
            baseline=deepcopy(observed)
            rows=route(observed,model,prior)
            assert rows==batch['rows'] and observed==baseline
            assert all(not x['automatic_registration'] for x in rows)
            assert sum(x['shortlist'] for x in rows)<=len(rows)//5
            assert all(x['blocked'] for x in rows if x['flag'])
            assert [x['split'] for x in rows]==[b['split'] for r in observed for b in r['safe']]
            choices=select(rows,2)
            assert all(x['original'] is None or x['original']>len(rows)//5 for x in rows if key(x) in choices)
            assert apply_votes(rows,dict.fromkeys(choices,'UNKNOWN'))==[
                key(x) for x in sorted((x for x in rows if x['shortlist']),key=lambda x:x['rank'])]


def test_alignment_and_rejected_votes():
    rows=read(R/'proposals.jsonl')[0]['rows']
    with pytest.raises(ValueError):
        apply_votes(rows,{})
    with pytest.raises(ValueError):
        apply_votes(rows,dict.fromkeys(select(rows,2),'!'))
    assert all(not x['automatic_registration'] for x in rows)


def test_duplicate_result_cannot_pass(tmp_path):
    batches=read(R/'proposals.jsonl')
    batches[0]['rows'][0]=batches[0]['rows'][1]
    path=tmp_path/'invalid.jsonl'
    path.write_text('\n'.join(map(json.dumps,batches)))
    with pytest.raises(ValueError):
        audit(path,plan)


def test_published_tables():
    for path,data in outputs().items():
        assert path.read_bytes()==data
