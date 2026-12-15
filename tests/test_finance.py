"""No external downloads in CI. Recount raw rows and check fail-closed decisions."""
import json
from pathlib import Path
from statistics import median
import numpy as np
import pytest
import torch
from models.finance_cells import encode, FIELDS
from serving.financial import load, resolve, extract, parse_amount
from tools.finance_trial import BASE, score, load_pdf
from tools.field_trial import metrics


def saved(name):
    return json.loads((BASE/(name+'.json')).read_text())


def test_manifest_separation_and_packet_coverage():
    sheets = saved('sheets')
    assert len(sheets)==len({r['sha256'] for r in sheets})==len({r['period'] for r in sheets})==19
    assert sum(r['split']=='evaluation' for r in sheets)==10
    spec=saved('packets')
    used=spec['refs']+sum(spec['groups'],[])
    assert len(set(used))==len(used)==len(set(r['sha256'] for r in spec['files']))==24
    assert set(used)=={r['key'] for r in spec['files']}


def test_stale_pdf_rejected(tmp_path):
    row=saved('sheets')[0]
    (tmp_path/row['key']).write_bytes(b'wrong PDF')
    with pytest.raises(ValueError,match='source mismatch'):
        load_pdf(tmp_path,row,False)


def test_empty_image_cannot_create_fields():
    torch.set_num_threads(1)
    im=np.full((600,1126),255,dtype=np.uint8)
    assert not encode(im).any()
    for phase in ['base','tuned']:
        nets=[load(BASE/'models',k,phase) for k in ('layout','kie')]
        for m,n in zip(nets,[2,4]):
            assert m(torch.from_numpy(encode(im))[None]).shape==(1,n)
        res=extract(im,*nets)
        assert res['eligible_for_registration'] is False
        assert all(field['value'] is None for field in res['fields'].values())


def test_conflicting_rows_and_low_confidence_hold():
    r=dict(label=FIELDS[1],kie=.95,layout=.84,box=[0,0,23,30],raw='2,549')
    assert resolve([r])[FIELDS[1]]['value']==2549
    assert resolve([r,dict(r,raw='2,949')])[FIELDS[1]]['reason']=='ambiguous'
    for row in (dict(r,kie=.64),dict(r,layout=.59),dict(r,raw='2.549')):
        assert resolve([row])[FIELDS[1]]['value'] is None


def test_wrong_cell_with_correct_digits_is_wrong():
    gold=dict(x=230,y=[130,154,177],values=[10,20,30])
    pred=dict(rows=[],fields={k:dict(value=v,box=[500,420,600,440]) for k,v in zip(FIELDS[1:],gold['values'])})
    assert all(s['status']=='wrong' for s in score(pred,gold))
    assert parse_amount('0')==0 and parse_amount('0,123') is None


@pytest.mark.parametrize('split',['dev','evaluation'])
def test_raw_field_recount(split):
    gold={r['key']:r for r in saved('sheets') if r['split']==split}
    exp=saved(split)
    assert set(exp)=={'base-base','base-tuned','tuned-base','tuned-tuned'}
    for entry in exp.values():
        counts=entry['counts']
        assert [r['key'] for r in entry['results']]==list(gold)
        decisions=[]
        for r in entry['results']:
            assert r['eligible_for_registration'] is False
            assert resolve(r['rows'])==r['fields']
            assert score(r,gold[r['key']])==r['score']
            decisions.extend(r['score'])
        for k in ('wrong','correct','hold'):
            assert sum(s['status']==k for s in decisions)==counts[k]
        for k in ('layout','role'):
            assert sum(s[k] for s in decisions)==counts[k]
        assert counts['exact_docs']==sum(all(s['status']=='correct' for s in r['score']) for r in entry['results'])


def test_boundaries_hold_and_raw_recount():
    spec=saved('packets')
    sizes={d['key']:d['pages'] for d in spec['files']}
    for group,r in zip(spec['groups'],saved('ir-boundaries'),strict=True):
        assert r['group']==group and r['gate']=='review'
        assert r['truth']==[int(i==0) for k in group for i in range(sizes[k])][1:]
        for k in ('int8','cover'):
            assert metrics(r['truth'],r[k])==r[k+'_score']


def test_serving_records():
    t=saved('triton')
    assert t['sha256']==json.loads((BASE.parent/'11/split.json').read_text())['model_sha256']
    assert sum(len(c['logits']) for c in t['cases'])==38
    for c in t['cases']:
        assert c['max_delta']==c['max_flips']==0
        for name,times in c['ms'].items():
            assert len(times)==10 and min(times)>0 and median(times)==c['median'][name]
    j=saved('vllm')
    gold={r['key']:r['number'] for name in ('manifest.json','number/manifest.json')
          for r in json.loads((BASE.parent/'21'/name).read_text())['cases']}
    rows=[r for r in j['rows'] if not r['warmup']]
    assert len(rows)==6 and median(r['ms'] for r in rows)==j['median_ms']
    for k,v in j['both_correct'].items():
        values=[r['raw'].strip() for r in rows if r['case']==k]
        assert len(values)==2 and v==(values==[gold[k]]*2)
