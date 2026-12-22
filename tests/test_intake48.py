import json
from pathlib import Path
from copy import deepcopy
import fitz
import pytest

from audit48 import score,iou,duration,ROOT
from stage48.packets import plan
from stage48.pipeline import header,split,parse,route,decide,intake
from stage48.load import request
from stage48.service import local,Ledger

def test_disjoint():
    old,new=plan(),plan(True)
    hashes=lambda p:{d['sha256'] for d in p['documents'].values()}
    assert len(hashes(old)|hashes(new))==24
    assert sum(d['pages'] for d in old['documents'].values())==118

@pytest.mark.parametrize('s,value',[('1,234.5','1234.5'),('0','0'),('NA',None),
                                    ('12,34',None),('12..0',None),('1O0',None),('1 2',None)])
def test_parse(s,value):
    assert parse(s)==value

def test_heading():
    a=header('G.19 Consumer Credit April 7, 2025')
    b=header('G.19 Consumer Credit May 7, 2025')
    assert a!=b and split([a,a,None,b,None])==[0,3]
    assert header('Consumer Credit Outstanding April 7, 2025') is None
    assert split([('notice','A'),('h41','A'),None,('h41','B')])==[0,3]

def test_route():
    r=dict(ocr='0',native='0',ink=True,vlm='8')
    assert not route('select',[r])
    assert route('all',[r])
    assert decide('select',r)[0]=='0'
    assert decide('all',r)[0] is None
    missing=dict(r,ocr=None,vlm='0')
    assert route('select',[r,missing])
    assert decide('select',missing)[0]=='0'
    assert decide('ocr',missing)[0] is None
    assert decide('retry',dict(missing,retry='0'))[0]=='0'

@pytest.mark.parametrize('mode',['ocr','select','all','retry'])
def test_masked_false_consensus(mode):
    fake=dict(ocr='123',vlm='123',native='123',retry='123',ink=False)
    assert decide(mode,fake)[0] is None
    assert decide(mode,dict(fake,ink=True,native='456'))[0] is None

def test_recount_bad_evidence_and_unmatched():
    row=json.loads((ROOT/'48/ocr.jsonl').read_text().splitlines()[0])
    one=deepcopy(row)
    one['documents'][0]['fields'][0]['box']=[1,1,2,2]
    counts=score(plan(),[one])['counts']
    assert counts['correct']==8 and counts['wrong']==1 and counts['three']==2
    row['documents'][0]['end']+=1
    counts=score(plan(),[row])['counts']
    assert (counts['hold'],counts['extra_wrong'],counts['three'])==(3,3,2)
    assert iou([0,0,1,2],[0,0,2,2])==.5
    assert duration([1,2,3,4])==[2.5,4]

def blank():
    with fitz.open() as doc:
        doc.new_page()
        return doc.tobytes()

def test_empty():
    result=intake(blank())
    assert result['registration'] is False
    assert result['documents'][0]['reason']=='unrecognized_or_mixed'
    with pytest.raises(ValueError):
        intake(b'broken')

def test_ledger(tmp_path):
    path=tmp_path/'test.db'
    store=Ledger(path)
    assert store.claim('key','a') is None
    assert store.claim('key','a')[0]==409
    store.commit('key','a','x')
    store.release('key')
    assert Ledger(path).claim('key','a')[1]['receipt']=='x'
    assert Ledger(path).claim('key','b')[0]==409

def test_loopback(tmp_path):
    source=blank()
    with local(tmp_path/'store') as srv:
        assert request(srv,'a',b'x')[0]==422
        assert request(srv,'a',source)[0]==201
        assert request(srv,'a',source)[0]==200
        assert request(srv,'a',source+b' ')[0]==409

def test_preflight_does_not_join_scans():
    from stage48.controls import safe_review
    r=safe_review(blank())
    assert r['state']=='review_packet' and r['check_pages']==[1]
    assert not r['documents'] and not r['registration']

def test_service_preserves_guard():
    from stage48.service import analyze
    assert analyze(blank())['state']=='review_packet'
    assert analyze(b'%PDF-invalid') is None
