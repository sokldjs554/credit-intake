import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfWriter
from webapp import server
from tools import field_trial as field


def held():
    records=json.loads((server.REC/'results.json').read_text())['records']
    return next(x['result'] for x in records if x['key']=='H02')


def test_quarantine_requires_reason_and_application():
    for page,note in [(4,' '),(6,'wrong type'),(5,'partial'),(4,'a'*161)]:
        with pytest.raises(ValueError):
            server.validate_quarantine(held(),page,note)


def test_wrong_document_cannot_release():
    result=server.validate_quarantine(held(),1,'wrong selection')
    assert result['adapted']['revision']==2
    assert result['adapted']['state']=='needs_review'
    with pytest.raises(ValueError):
        server.register(dict(key='H02',result=result))


def test_quarantine_keeps_audit_range():
    result=server.validate_quarantine(held(),4,'different company')
    assert result['quarantine']==dict(page=4,reason='different company')
    assert result['adapted']['state']=='ready'
    assert result['docs'][1]['range']==dict(first=4,last=5)
    assert len(result['docs'])==6


def test_unknown_source_blocked_even_with_ready_flag():
    with pytest.raises(ValueError):
        server.register(dict(key='external',result={'adapted':{'state':'ready'}}))


def test_no_password_pdf():
    writer=PdfWriter()
    writer.add_blank_page(200,300)
    writer.encrypt('')
    buf=BytesIO()
    writer.write(buf)
    with pytest.raises(ValueError,match='encrypted'):
        server.analyze(buf.getvalue())


def test_external_metrics_repeat():
    folder=field.OUT
    raw=(folder/'field-manifest.json').read_bytes()
    spec=json.loads(raw)
    assert spec['script']==sha256(Path(field.__file__).read_bytes()).hexdigest()
    assert spec['protocol']==sha256((server.ROOT/'docs/field-protocol.md').read_bytes()).hexdigest()
    runs=[]
    for file in ['field-results.json','field-repeat.json']:
        trial=json.loads((folder/file).read_text())
        assert trial['manifest']==sha256(raw).hexdigest()
        rows=trial['rows']
        assert [r['group'] for r in rows]==spec['groups']
        assert len(rows)==12 and sum(r['pages'] for r in rows)==107
        for row in rows:
            row.pop('ms')
            row.pop('clip_ms',None)
            ids=[k for k in row['group'] for i in range(spec['docs'][k]['n'])]
            truth=[int(a!=b) for a,b in zip(ids,ids[1:])]
            assert row['truth']==truth
            assert row['gate']=='review' and row['parts']==0
            for model in ['clip','int8']:
                if model in row:
                    assert row[model+'_score']==field.metrics(truth,row[model])
        runs.append(rows)
    assert runs[0]==runs[1]
    for model,expected in [('int8',(0,0,23)),('clip',(14,10,4))]:
        scores=[r[model+'_score'] for r in rows if model in r]
        assert tuple(sum(x[k] for x in scores) for k in ('tp','fp','fn'))==expected
    assert sum(r.get('first_correct',0) for r in rows)==24
