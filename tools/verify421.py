"""Verify a Windows 42.1 aggregate against the four synthetic PDF specifications."""
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / 'records/42/pdf421-windows.json'
KEYS = ('H07', 'H02', 'H06', 'N05')


def require(value, reason):
    if not value:
        raise ValueError(reason)


def winner(prob):
    require(len(prob) == 5 and all(0 <= p <= 1 for p in prob)
            and math.isclose(sum(prob), 1, abs_tol=1e-5), 'invalid probabilities')
    require(prob.count(max(prob)) == 1, 'tied class')
    return prob.index(max(prob))


def verify(report):
    code = (ROOT / 'pdf421/paired.py').read_bytes().replace(b'\r\n', b'\n')
    require(report['source_sha256'] == sha256(code).hexdigest(), 'source mismatch')
    require(report['manifest'] == '4e6ae32fcb84c30ac99e6b900295bf7bbbd74a79e8c54072386f1b902d523981',
            'original kit mismatch')
    require(report['version'] == '42.1' and report['completed'] and report['model'] == '40 FP32'
            and report['source'] == 'synthetic PDFs' and report['registration'] == 'synthetic loopback only',
            'execution scope')
    cases = {}
    for folder in ('21', '21/number'):
        data = json.loads((ROOT / 'records' / folder / 'manifest.json').read_bytes())
        cases.update({c['key']: c for c in data['cases']})
    rows = report['rows']
    require(len(rows) == 8 and {(r['key'], r['repeat']) for r in rows}
            == {(k, i) for k in KEYS for i in (1, 2)}, 'cases or repeats')
    repeats, changes = {}, Counter()
    total = 0
    for row in rows:
        k = row['key']
        spec = cases[k]
        comparable = {key: value for key, value in row.items()
                      if key not in ('analysis_ms', 'with_mock_ms', 'repeat')}
        require(repeats.setdefault(k, comparable) == comparable, k + ' non-repeatable')
        require(row['spans_match'] and row['parallel']['split_match']
                and row['pages'] == spec['spans'][-1][-1], k + ' split')
        ready = k in ('H07', 'H02')
        require(row['initial'] == ('ready' if k == 'H07' else 'needs_review')
                and row['quarantined'] is (k == 'H02'), k + ' input state')
        require(row['after'] == ('ready' if ready else 'needs_review')
                and row['rows'] == int(ready) and row['expected_outcome'] is True, k + ' writes')
        require(row['docs'] == len(row['trace']), k + ' document count')
        if k == 'H06':
            require(not row['trace'] and row['issues'] == ['footer'], 'footer should block classification')
            continue
        if ready:
            require(row['ready_fields_match'] and row['evidence']['agree'] == 4 and not row['issues'],
                    k + ' field validation')
        else:
            require('field:company' in row['issues'] and row['evidence'].get('missing_base') == 4,
                    'N05 missing hold evidence')
        require(row['classes_match'] and [t['chosen'] for t in row['trace']] == spec['types']
                and [[t['first'], t['last']] for t in row['trace']] == spec['spans'], k + ' roles')
        for t in row['trace']:
            total += 1
            new = winner(t['reference_probabilities'])
            old = winner(t['native_probabilities'])
            require(new == t['reference'] == t['chosen'], 'extra retry changed the class')
            if t['old'] != new:
                require(t['old'] == -1 and t['old_reason'] == 'disagree' and old != new
                        and t['ocr']['2'] == t['ocr']['3'] == new, 'conflict evidence')
                changes[(old, new)] += 1
            else:
                require(old == new, 'unexpected native prediction')
    require(report['passed'] == len(rows) and report['all_expected'] is True, 'summary')
    return dict(passed=len(rows), classified=total, restored=sum(changes.values()),
                transitions={f'{a}->{b}': n for (a, b), n in changes.items()})


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else WINDOWS
    print(verify(json.loads(path.read_bytes())))
