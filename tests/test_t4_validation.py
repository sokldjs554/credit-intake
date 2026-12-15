import hashlib
import json

import pytest
from tools.verify_t4 import RAW, verify


def test_uploaded_t4_run():
    saved = json.loads((RAW.parent/'verified.json').read_text())
    assert hashlib.sha256(RAW.read_bytes()).hexdigest() == saved.pop('raw_sha256')
    cpu = saved.pop('cpu_check')
    assert all(row['max_delta'] == 0 for row in cpu['replay_vs_packaged_ref'].values())
    assert verify(json.loads(RAW.read_text())) == saved
    assert saved['totals'] == dict(positions=38,last_flips=0,tp=13,tn=25,fp=0,fn=0)
    assert saved['observations'] == 30


@pytest.mark.parametrize('damage', ['signal','median','missing','sha','complete'])
def test_t4_rejects_inconsistent_evidence(damage):
    data = json.loads(RAW.read_text())
    if damage == 'signal':
        data['rows'][0]['logits'][0] *= -1
    elif damage == 'median':
        data['rows'][1]['median_ms'] = 1
    elif damage == 'missing':
        data['rows'].pop()
    elif damage == 'sha':
        data['sha256'] = '0'*64
    else:
        data['complete'] = False
    with pytest.raises(ValueError):
        verify(data)
