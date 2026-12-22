"""No protected inputs or private model needed."""
from copy import deepcopy
from pathlib import Path
import sys
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'stage44'))
from controls44 import controls, lines
from proof44 import enforce, inspect
from run44 import old_gate, find_model, forward, FP32


def example():
    number='001274'
    packet='a'*16
    docs=[]
    for page,role in enumerate(range(5),1):
        e=dict(candidate=number,previous=number,status='agree',views=[number]*2)
        row=dict(page=page,id=f'{page}-1',revision=1,slot='기업번호',label='기업 번호',
                 value=number,digit_views=[number]*2,runs=6,crosscheck=e)
        docs.append(dict(range=dict(first=page,last=page),id=f'{packet}-{page}-{page}',
                         adapted=dict(joint=role),rows=[] if role==3 else [row]))
    return dict(sha256=packet*4,docs=docs,split=dict(raw=['1/1']*5),
                adapted=dict(state='ready',issues=[],fields=dict(number=number),packet_id=packet,revision=1))


def test_prior_gate_and_preservation():
    x=example()
    y=deepcopy(x)
    old_gate(y)
    assert not enforce(y)['eligible'] and y['adapted']['state']=='needs_review'
    original=deepcopy(x)
    assert enforce(x)['eligible'] and x==original
    assert len(inspect(x)['evidence'])==4


def test_perturb_and_common_failure():
    x=example()
    out=controls(x)
    assert len(out['blocked'])==12 and all(out['blocked'].values())
    assert out['common_error_undetected']
    assert x==example()


@pytest.mark.parametrize('key,val',[
    ('label','등록번호'),('value',''),('runs',5),('digit_views',['001274']),
    ('slot','other'),('page',True),('id','1-2'),('crosscheck',{}),('value','００１２７４')])
def test_require_evidence(key,val):
    x=example()
    lines(x)[0][key]=val
    assert not enforce(x)['eligible'] and not x['adapted']['fields']


def test_no_stale_acceptance():
    x=example()
    x['adapted']['revision']=True
    assert 'stale' in inspect(x)['reasons']
    x=example()
    x['docs'][2]['range']['last']=4
    assert 'coverage' in inspect(x)['reasons']
    x=example()
    x['docs'][2]['adapted']['joint']=0
    assert 'composition' in inspect(x)['reasons']


def test_mismatched_model_rejected(tmp_path):
    directory=tmp_path/'private-43-1'
    directory.mkdir()
    path=directory/'ocr-fp32.onnx'
    path.write_bytes(bytes(494891))
    with pytest.raises(SystemExit):
        find_model(tmp_path)
    with pytest.raises(ValueError,match='fingerprint'):
        forward(path.read_bytes(),FP32)
