import json
import pytest

from check_gpu67 import verify, summarize, RECORDS


def test_gpu_record():
    assert len(verify().splitlines()) == 7


@pytest.mark.parametrize('issue', ['cpu','weight','duplicate','missing','nan','short','p50','p95','delta','peak'])
def test_gpu_bad_input(issue):
    data = json.loads((RECORDS/'gpu67-result.json').read_bytes())
    r = data['rows'][0]
    if issue == 'cpu':
        data['device'] = 'cpu'
    elif issue == 'weight':
        data['weights']['focus'] = ''
    elif issue == 'duplicate':
        data['rows'][-1] = r
    elif issue == 'missing':
        data['rows'].pop()
    elif issue == 'nan':
        r['ms'][0] = float('nan')
    elif issue == 'short':
        r['ms'].pop()
    elif issue in ('p50', 'p95'):
        r[issue+'_ms'] += .01
    elif issue == 'delta':
        r['max_abs_diff'] = .011
    elif issue == 'peak':
        r['peak_bytes'] = 0
    with pytest.raises(ValueError):
        summarize(data)
