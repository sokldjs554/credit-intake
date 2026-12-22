from pathlib import Path
import numpy as np
import pytest
from serving import digits41 as ocr
from experiments.margins import normalize
from webapp import server as w
import json

ROOT = Path(__file__).resolve().parents[1]


def fake(*predictions):
    pred=iter(predictions)
    def run(x):
        assert x.shape==(1,1,32,160) and x.dtype==np.float32
        z=np.zeros((1,40,11),dtype='float32')
        for i,s in enumerate(next(pred)):
            z[0,2*i,int(s)+1]=1
        return z
    return run


def ink():
    a=np.full((48,95),240,dtype='uint8')
    a[13:34,12:60:3]=20
    return a


@pytest.mark.parametrize('seq,value,status',[
    (['000012']*2,'000012','agree'),
    (['999999']*2,'011111','conflict'),
    (['121212','101010','232323'],'121212','unstable'),
    (['111111','000000','000000'],'000000','agree'),
    (['000000',''],'000000','unstable'),
    (['01']*2,'000001','invalid'),
    (['012345']*2,'','missing_base')])
def test_checks(seq,value,status):
    assert ocr.review_number(fake(*seq),ink(),value)['status']==status


def test_empty_and_model_guard():
    assert ocr.review_number(fake(),ink()*0,'123456')['status']=='empty'
    with pytest.raises(ValueError):
        ocr.cpu_model(ROOT/'models/synthetic-digits.onnx')
    with pytest.raises(ValueError):
        ocr.read(lambda x:np.full((1,40,11),np.nan),ink())


def test_margins():
    img=ink()
    assert len(normalize(img))<len(img)
    img[1,:]=0
    assert normalize(img) is img


def test_recheck_after_quarantine():
    r=next(x['result'] for x in json.loads((w.REC/'results.json').read_text())['records'] if x['key']=='H02')
    target=next(t for t in r['docs'][0]['rows'] if t['slot']=='기업번호')
    target['crosscheck']={'status':'conflict'}
    w.validate_quarantine(r,4,'다른 회사')
    assert r['adapted']['state']!='ready'
    with pytest.raises(ValueError):
        w.register({'key':'H02','result':r})


def test_cpu_fixture():
    forward=ocr.cpu_model(ROOT/'models/synthetic-digits.onnx',fixture=True)
    with np.load(ROOT/'local41/fixture.npz') as data:
        assert len(data['gray'])==4
        for a,v in zip(data['gray'],data['old'],strict=True):
            assert ocr.review_number(forward,a,v)['status']=='agree'
