import pytest
from audit69 import verified,rows,rank_set,R,collect,jobs,build
from stage69.features import heading,geometry,pages
from stage69.policy import score
from stage69.plan import spec

def test_banner():
    s='올해중소기업신규사업지원[붙임3]지원신청서'
    assert heading(s,[s.replace('3','2')])==('붙임3]지원신청서',True)
    assert heading('붙임1사업계획서',['붙임2사업계획서'])==('붙임1사업계획서',False)
    assert heading(s,['다른제목'])==(s,False)

def test_nonfinite():
    with pytest.raises(ValueError):
        score(dict(x=float('nan')),dict(bias=0,coefficients=dict(x=(1,1,1))))

def test_rank_uses_no_labels():
    edges=[dict(layout=dict(review=True,priority=i%2),z=1,y=i) for i in range(6)]
    assert rank_set(edges,'layout',2)=={1,3}
    assert rank_set([dict(e,y=0) for e in edges],'layout',2)=={1,3}
    with pytest.raises(ValueError):
        rank_set(edges,'layout',7)

def test_marked_remains_pending():
    for row in rows(R/'output.jsonl'):
        d=verified(row)
        for a,b in zip(d['candidate'],d['layout'],strict=True):
            if a['review'] or a['split']!=b['split']:
                assert b['review'] and b['decision'] is None

def test_drift():
    r=rows(R/'output.jsonl')[0]
    r['layout'][0]['split']^=1
    with pytest.raises(ValueError):
        verified(r)

def test_no_missing_packets():
    with pytest.raises(ValueError):
        collect(rows(R/'output.jsonl')[:-1],jobs())

def test_holdout():
    s=spec()
    px=[x for d in s['docs'].values() for x in d['pixels']]
    assert len(set(px))==len(px)==126 and len(set(s['issuers']))==15
    assert all(d['max_prior']<.94 for d in s['docs'].values())

def test_original_regression():
    from csv import DictReader
    seen={(int(e['packet']),int(e['right'])):e for e in DictReader((R/'regression.csv').read_text().splitlines())
          if e['group']=='original' and e['candidate_flag']=='0' and e['candidate']!=e['y']}
    assert set(seen)=={(3,8),(10,12),(14,4)}
    assert all(e['layout_flag']=='1' for e in seen.values())
    assert seen[14,4]['layout']=='1'

def test_one_page():
    import fitz
    with fitz.open() as d:
        d.new_page()
        assert geometry(pages(d.tobytes()))==[]

def test_rebuild():
    for name,content in build().items():
        assert content.encode()==(R/name).read_bytes()

def test_manual_repeat_and_protect(tmp_path,monkeypatch):
    from stage69 import manual
    monkeypatch.setattr(manual,'packet',lambda *args:b'%PDF-test')
    path=manual.prepare(tmp_path,1,'original')
    assert manual.prepare(tmp_path,1,'original')==path
    path.write_bytes(b'different')
    with pytest.raises(ValueError):
        manual.prepare(tmp_path,1,'original')
    assert path.read_bytes()==b'different'

def test_shared_features():
    from stage69.features import describe
    from stage64.data import read
    from stage69 import shared
    import fitz
    with fitz.open() as d:
        for i in [0,1]:
            p=d.new_page()
            p.insert_text((40,70),'Header '+str(i))
        pdf=d.tobytes()
    result=[]
    from unittest.mock import patch
    with patch('stage64.data.ocr',return_value=''):
        read(pdf,page_observer=lambda *a:result.append(describe(*a)))
    assert geometry(pages(pdf))==geometry(result)
    with pytest.raises(ValueError):
        shared.check({'layout':[0]},{'layout':[1]})

def test_pdf_trailer_changes_only():
    from stage69.manual import fingerprint
    b=b'%PDF-1.7\ntrailer\n<</Size 1/ID[<AAA><BBB>]>>\nstartxref\n20\n%%EOF\n'
    assert fingerprint(b)==fingerprint(b.replace(b'AAA',b'ACC'))
    assert fingerprint(b)!=fingerprint(b.replace(b'Size 1',b'Size 2'))
