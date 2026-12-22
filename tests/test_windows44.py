"""Audit the eight synthetic PDF observations, including the undetected control."""
import json
from pathlib import Path
import pytest
from tools.audit44 import audit


def results():
    return json.loads((Path(__file__).resolve().parents[1]/'records/44/windows.json').read_bytes())


def test_windows44_summary():
    summary = audit(results())
    assert (summary['baseline']['passed'],summary['packet']['passed'])==(4,8)
    assert summary['packet']['writes']==4 and not summary['packet']['wrong_writes']


@pytest.mark.parametrize('path,value', [
    ('model_sha256','different'),
    ('source.run44.py','changed'),
    ('rows.0.packet.proof.evidence.1.page',1),
    ('rows.1.packet.quarantined',False),
    ('rows.2.packet.rows',1),
    ('rows.3.packet.issues',[]),
    ('rows.4.controls.common_error_undetected',False),
    ('rows.4.controls.blocked.empty',False),
    ('rows.5.packet.repeat_ok',False),
    ('rows.6.repeat',1),
    ('summary.packet.median_ms',0),
])
def test_windows44_rejects_contradictions(path,value):
    r=results()
    if path.startswith('source.'):
        r['source'][path.partition('.')[2]]=value
    else:
        cursor=r
        *parents,key=path.split('.')
        for part in parents:
            cursor=cursor[int(part) if isinstance(cursor,list) else part]
        cursor[key]=value
    with pytest.raises(ValueError):
        audit(r)
