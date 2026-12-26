"""Verify only the frozen T4 run, without importing torch or executing the notebook."""
import ast
import base64
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import struct
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / 'records/87'


def reference():
    doc = json.loads((R / 'gpu87.ipynb').read_bytes())
    code = ast.parse(''.join(doc['cells'][1]['source']))
    payload = base64.b64decode(ast.literal_eval(code.body[-1].value), validate=True)

    def array(z, name, dtype):
        with z.open(name + '.npy') as f:
            if f.read(8) != b'\x93NUMPY\x01\x00':
                raise ValueError('unexpected numpy format')
            header = ast.literal_eval(f.read(int.from_bytes(f.read(2), 'little')).decode('ascii'))
            if header['descr'] != dtype or header['fortran_order']:
                raise ValueError('unexpected dtype')
            buf = f.read()
            if dtype == '|u1':
                return buf
            if header['shape'] != (485, 1):
                raise ValueError('unexpected reference size')
            return struct.unpack('<485f', buf)

    with ZipFile(io.BytesIO(payload)) as z:
        if array(z, 'onnx', '|u1') != (R / 'boundary.onnx').read_bytes():
            raise ValueError('ONNX mismatch')
        if array(z, 'network', '|u1') != (R.parent / '84/network.json').read_bytes():
            raise ValueError('network mismatch')
        y = array(z, 'y', '<f4')
        ref = array(z, 'ref', '<f4')
    if set(y) != {0., 1.} or not all(map(math.isfinite, ref)):
        raise ValueError('bad reference')
    correct = sum((logit >= 0) == label for logit, label in zip(ref, y, strict=True))
    return hashlib.sha256(payload).hexdigest(), correct, min(map(abs, ref))


def summarize(data):
    sha, correct, margin = reference()
    if (data['stage'], data['sha256'], data['n']) != (87, sha, 485):
        raise ValueError('wrong input')
    if 'trt_error' in data or not data.get('tensorrt') or data['engine_bytes'] <= 0:
        raise ValueError('no complete engine result')
    rows = []
    for batch in ('1', '32'):
        for mode in ('torch_fp32', 'trt_fp16_allowed'):
            m = data[mode][batch]
            if not 0 <= m['max_diff'] < margin or m['flips'] != 0 or m['correct'] != correct:
                raise ValueError('frozen reference discrepancy')
            ns = sorted(m['ns'])
            if len(ns) != 500 or any(type(t) is not int or t <= 0 for t in ns):
                raise ValueError('timing samples')
            p50 = (ns[249] + ns[250]) / 2000
            p95 = (19 * ns[474] + ns[475]) / 20000
            if not math.isclose(m['p50_us'], p50) or not math.isclose(m['p95_us'], p95):
                raise ValueError('percentile mismatch')
            if mode == 'torch_fp32':
                base50, base95 = p50, p95
            rows.append(dict(batch=batch, engine=mode, n=len(ns), correct=correct,
                evaluated=data['n'], flips=m['flips'], max_logit_diff=m['max_diff'],
                min_reference_margin=margin, p50_us=p50, p95_us=p95,
                p50_reduction_pct=round(100*(1-p50/base50), 4),
                p95_reduction_pct=round(100*(1-p95/base95), 4)))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


if __name__ == '__main__':
    print(summarize(json.loads((R/'gpu87-result.json').read_bytes())), end='')
