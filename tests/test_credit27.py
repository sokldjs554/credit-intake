import json
import subprocess
from PIL import Image
import pytest

from credit27.checks import baseline
from credit27.compare import candidate, collapse
from credit27.receipt import iou, truth
from credit27.report import digits, checks
from tools.local_finance_ocr import audit, unpack


def test_ctc_and_review():
    assert collapse([2,2,0,2,1],[1,.5,.2,.8,.9]) == ('110',.8)
    assert candidate(('77',.95),('77',.96)) == '77'
    assert not candidate(('77',.94),('77',1.))
    assert not candidate(('77',1.),('78',1.))


def test_engine_failure_is_counted(tmp_path, monkeypatch):
    def fail(*args):
        raise subprocess.CalledProcessError(-8,'tesseract')
    monkeypatch.setattr('credit27.checks.read_cell',fail)
    Image.new('L',(28,16)).save(tmp_path/'sample.png')
    row = baseline(('a',0,tmp_path/'sample.png','111',False))
    assert row['reason']=='engine_-8'
    assert digits([row],'cell26')['CER']==1.
    assert digits([row],'cell26')['hold']==1
    with pytest.raises(ValueError):
        checks([],[])


def test_kie_ground_truth():
    assert iou([0,0,10,10],[5,0,10,10])==.5
    assert iou([0,0,1,1],[1,1,2,2])==0
    d = {'gt_parse':{'total':{}}, 'valid_line':[]}
    assert truth(d,'total_price')==('unlabelled',None)
    d['gt_parse']['total']['total_price']='1'
    assert truth(d,'total_price')==('ambiguous',None)


def fixture(root):
    pages = []
    for i, split in enumerate(['train','test']):
        Image.new('L',(10,10),color=i).save(root/f'{i}.png')
        label = dict(Dataset=dict(images=dict(width=10,height=10,writer_num='W'+str(i)),
            annotations=[dict(polygon=dict(type=0,text='가 나',points=[0,0,9,0,0,9,9,9]),
                              bbox=dict(x=0,y=0,width=9,height=9))]))
        (root/f'{i}.json').write_text(json.dumps(label))
        pages.append(dict(image=f'{i}.png',label=f'{i}.json',template='F'+str(i),
                          transaction='T'+str(i),split=split))
    config = dict(source='632',pages=pages,type_map={'0':'hand'})
    (root/'manifest.json').write_text(json.dumps(config))
    return config


def test_local_counts_never_export_labels(tmp_path):
    fixture(tmp_path)
    r = audit(tmp_path,True,lambda page:'가 다')
    assert r['metrics']['hand']['WER']==.5
    assert r['metrics']['hand']['CER']==1/3
    assert 'W1' not in str(r) and '가' not in str(r)
    assert r['counts']['train_hand']==1 and not r['eligible_for_registration']


@pytest.mark.parametrize('bad',['template','transaction','writer','bounds','dup','path'])
def test_invalid_corpus_rejected(tmp_path,bad):
    cfg = fixture(tmp_path)
    a,b = cfg['pages']
    doc = json.loads((tmp_path/'1.json').read_text())
    if bad in ('template','transaction'):
        b[bad]=a[bad]
    elif bad=='writer':
        doc['Dataset']['images']['writer_num']='W0'
    elif bad=='bounds':
        doc['Dataset']['annotations'][0]['bbox']['width']=12
    elif bad=='dup':
        b['image']=a['image']
    else:
        b['image']='../no-file'
    (tmp_path/'1.json').write_text(json.dumps(doc))
    (tmp_path/'manifest.json').write_text(json.dumps(cfg))
    with pytest.raises((ValueError,FileNotFoundError)):
        audit(tmp_path)


def test_other_finance_schema():
    d = dict(Dataset={'identifier':'IMG_OCR_6_F'},Images={},bbox=[
        dict(data='가', x=[1,1,4,4],y=[1,4,1,4])])
    assert list(unpack(d,'71301',{}))[0][3:5] == ('unspecified',(1,1,4,4))
