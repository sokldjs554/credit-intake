"""Offline audit of the reported CUDA timings. No model execution or pickle loading."""
import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import median

BASE = Path(__file__).resolve().parent
RECORDS = BASE / 'records/67'
WEIGHTS = {
    'focus': 'e617ad2776d6f6016d40abba703087f90166bf642d85a18668436df8249e9a06',
    'order': 'f3a22190190d45bca195d0937f9d6f9cd0253604c73dc9562f01773c1b3c9c8a',
}
ORIGINAL = '0d138e0f0bba2e083c85537948fa883ebb8c084801622c07537f0dedb04cef36'


def number(v):
    return type(v) in (float, int) and isfinite(v)


def summarize(data):
    if (data['device'] != 'cuda' or not data['gpu'] or not data['cuda']
            or data['weights'] != WEIGHTS or data['seed'] != 670
            or data['input'] != 'synthetic tensors, no OCR or files'):
        raise ValueError('unexpected hardware, model or protocol')
    expected = {(p, n) for p in (3, 8, 14) for n in (1, 2)}
    out = []
    for r in data['rows']:
        key = r['pages'], r['passes']
        if any(type(k) is not int for k in key) or key not in expected:
            raise ValueError('unexpected or duplicate condition')
        expected.remove(key)
        ms = r['ms']
        if len(ms) != 100 or not all(number(t) and t > 0 for t in ms):
            raise ValueError('invalid samples')
        p50, p95 = median(ms), sorted(ms)[94]
        for field, value in [('p50_ms', p50), ('p95_ms', p95)]:
            if not number(r[field]) or not isclose(r[field], value, rel_tol=0, abs_tol=1e-10):
                raise ValueError('inconsistent '+field)
        delta = r['max_abs_diff']
        peak = r['peak_bytes']
        if not number(delta) or not 0 <= delta <= .01 or type(peak) is not int or peak <= 0:
            raise ValueError('invalid reported memory or output difference')
        out.append(dict(pages=key[0], passes=key[1], samples=len(ms), p50_ms=p50,
                        p95_ms=p95, peak_bytes=peak, peak_MiB=peak/2**20, max_abs_diff=delta))
    if expected:
        raise ValueError('missing conditions')
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=list(out[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(out)
    return output.getvalue()


def verify(model_dir=None):
    raw = (RECORDS/'gpu67-result.json').read_bytes()
    if sha256(raw).hexdigest() != ORIGINAL:
        raise ValueError('uploaded record changed')
    if model_dir is not None:
        for name, expected in WEIGHTS.items():
            if sha256((model_dir/(name+'.pt')).read_bytes()).hexdigest() != expected:
                raise ValueError('model mismatch: '+name)
    data = json.loads(raw)
    report = summarize(data)
    if (RECORDS/'gpu67.csv').read_bytes() != report.encode():
        raise ValueError('summary changed')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--models', type=Path)
    parser.add_argument('--replay', type=Path, help='check a new GPU run, leaving the original untouched')
    args = parser.parse_args()
    report = verify(args.models)
    if args.replay:
        report = summarize(json.loads(args.replay.read_bytes()))
    print(report, end='')
