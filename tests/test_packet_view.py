"""Guard the summary in the read-only experiment tab against drift."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / 'webapp/app.js').read_text(encoding='utf-8')
CASES = json.loads(SCRIPT.split('const boundaries=', 1)[1].split(';\n', 1)[0])


def test_original_boundaries_match_experiment():
    with (ROOT / 'records/121/test/boundaries.csv').open(encoding='utf-8-sig') as f:
        rows = [
            [r['issuer'], int(r['right']), int(r['truth']), int(r['proposal']),
             int(r['alert'] == 'True'), int(r['decision121']), int(r['alert121'] == 'True')]
            for r in csv.DictReader(f) if r['condition'] == 'original'
        ]
    assert CASES == rows
    assert len(CASES) == 49


def test_experiment_counts_and_regression():
    for name, field in [('기존', 3), ('후속 후보', 5)]:
        errors = [r for r in CASES if r[field] != r[2]]
        flags = sum(r[field + 1] for r in CASES)
        misses = sum(not r[field + 1] for r in errors)
        assert (f'<tr><td>{name}</td><td>{len(errors)}</td>'
                f'<td>{flags}</td><td>{misses}</td></tr>') in SCRIPT
    losses = [(org, p) for org, p, truth, old, a, new, b in CASES
              if truth != old and truth != new and a and not b]
    assert ('충청대학교', 9) in losses
