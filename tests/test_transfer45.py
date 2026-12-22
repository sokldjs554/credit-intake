"""No model downloads. Verify contracts and an exact numerical regression."""
import numpy as np
import pytest
from PIL import Image

from stage45.reader import parse,view
from stage46.propose import choose,ranges,weighted_vote
from audit_transfer import confusion,state,aggregate
from stage46.corpus import manifest

@pytest.mark.parametrize('raw,expected',[
    ('7993 6615 1378',['7993','6615','1378']),
    (' 81.0 | NA | 0 ',['81.0',None,'0']),
    ('0.5 -8 1e4',['0.5',None,None]),
    ('7 11',[None]*3),('1 2 3 4',[None]*3),('',[None]*3),
    ('nan INF null',[None]*3)])
def test_strict_output(raw,expected):
    assert parse(raw)==expected

def test_decimal_and_hold():
    assert state(None,'0')=='hold'
    assert state('0','0.00')=='correct'
    assert state('70.02','70.2')=='wrong'

@pytest.mark.parametrize('scope,x', [('group',172),('bank',307)])
def test_negative_control_removes_data_before_resizing(scope,x):
    image=Image.new('RGB',(1200,860),'white')
    image.paste('black',(x,0,1200,860))
    assert view(image,scope,'masked').getextrema()==((255,255),)*3
    assert view(image,scope,'table').getextrema()!=((255,255),)*3
    assert view(image,scope,'table').tobytes()==view(image,scope,'repeat').tobytes()

def test_precision_regression():
    weights=np.array([[1.,.7531851,.2658018,.6443091,.3204528]],dtype='float32')
    labels=np.ones_like(weights,dtype='int64')
    assert (labels*weights).sum()/weights.sum()>1
    assert weighted_vote(labels,weights)==[1.]
    assert weighted_vote(labels*0,weights)==[0.]

@pytest.mark.parametrize('x',[np.nan,np.inf,-1,0])
def test_bad_votes(x):
    with pytest.raises(ValueError):
        weighted_vote(np.ones((1,5)),np.full((1,5),x))

def test_known_and_missing_counters():
    assert choose(1,(1,1,0),(2,3),(3,3))==(0,'counter_continues')
    assert choose(0,(0,0,0),(2,2),(1,4))==(1,'page_reset')
    assert choose(.51,(0,0,0),None,None)==(1,'visual')
    assert choose(.8,(0,0,1),None,None)==(0,'header_continues')

def test_packet_first_page_not_counted():
    assert ranges([])==[(1,1)]
    assert ranges([0,1,1])==[(1,2),(3,3),(4,4)]
    assert confusion([0,1,1],[1,1,0])==(1,1,1,0)
    assert aggregate([(1,1,1,0)])['f1']==.5
    with pytest.raises(ValueError):
        confusion([0,1],[0])

def test_no_digest_overlap():
    old={x['digest'] for x in manifest('22/field-manifest.json')['docs'].values()}
    old.update(x['sha256'] for g in manifest('25/forms.json') for x in g['documents'])
    docs=sum(manifest('46/manifest.json')['groups'],[])
    assert len(docs)==len({x['digest'] for x in docs})==72
    assert not old.intersection(x['digest'] for x in docs)
    assert sum(x['pages'] for x in docs)==len({p for x in docs for p in x['pixels']})==174

from stage45.evidence import agree
from stage47.headers import normalize,combine

def test_zero_requires_evidence():
    assert agree('0.00',None,'0')[0] is None
    assert agree('0.00','0','0')[0]=='0.00'
    assert agree('0','0','1')[0] is None
    assert agree('33','34','34')[1]=='model_conflict'
    assert agree(None,'11','11')[0] is None

def test_same_heading_suppressed_across_body():
    h=normalize('예금 상품 설명서 １２')
    assert h==normalize('예금상품설명서12')
    hits,why=combine([(True,h),(True,None),(True,h),(True,'대출약관'),(False,None)],
                     [1,1,0,1])
    assert hits==[0,0,1,1]
    assert why==['body','same_heading','new_heading','image_fallback']

def test_manifest47_disjoint():
    first=sum(manifest('46/manifest.json')['groups'],[])
    spec=manifest('47/manifest.json')
    dev=spec['dev']
    second=sum(spec['groups'],[])
    assert len(second)==24 and sum(r['pages'] for r in second)==86
    pixels=[p for x in first+dev+second for p in x['pixels']]
    assert len(set(pixels))==len(pixels)

from stage47.revision import revised

def test_product_summary_then_full_then_new_application():
    a='예금상품설명서'
    x=[(True,t) for t in [a+'요약',None,a+'전체',a+'요약','다른상품설명서전체','제3조계약내용']]
    assert revised(x)==[0,0,1,1,0]

def test_unreadable_packet_not_merged():
    assert revised([(True,'대출약관'),(False,None)]) is None
    assert revised([(True,'대출약관'),(True,'대출약관')])==[1]

def test_followup_disjoint():
    previous=sum(manifest('46/manifest.json')['groups'],[])
    spec=manifest('47/manifest.json')
    first=previous+spec['dev']+sum(spec['groups'],[])
    extra=sum(manifest('47/extra.json'),[])
    assert len(extra)==18 and sum(r['pages'] for r in extra)==63
    assert not {p for r in extra for p in r['pixels']}.intersection(p for r in first for p in r['pixels'])
    assert len({p for r in extra for p in r['pixels']})==63

def test_audit_actual_runs():
    import audit_transfer as a
    assert a.vlm()['all']['table']['correct']==49
    assert a.vlm()['masked']['filled']==8
    assert a.evidence()['guarded']==dict(correct=28,wrong=0,hold=2,exact=8,no_evidence_fills=0)
    assert a.manuals()['all']['combined']['fp']==9
    assert a.followup()['after']['exact']==6
    assert a.boundary()['original']['all']['combined']['fn']==9
