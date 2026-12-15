"""Verify a saved boundary run, optionally replay its exact FP32 inputs with CPU ORT."""
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
import statistics
import zipfile

from tools.trt_boundary import HASH

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'records/24/credit-t4-bexclte8-result.json'
CASES = ('H07', 'H02', 'H06')


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify(data):
    check(data['complete'] is True and data['sha256'] == HASH, 'incomplete or wrong model')
    check(data['precision'] == 'FP32 TF32 off' and data['device'] == 0 and data['gpus'], 'configuration')
    check(tuple(r['case'] for r in data['rows']) == CASES, 'case list')
    manifest = json.loads((ROOT/'records/21/manifest.json').read_text())
    spans = {r['key']: r['spans'] for r in manifest['cases']}
    timings, rows = [], []
    for r in data['rows']:
        key = r['case']
        n = spans[key][-1][1]
        ms = r['ms']
        check(len(ms) == 10 and all(math.isfinite(t) and t > 0 for t in ms), 'timings')
        check(statistics.median(ms) == r['median_ms'], 'median')
        timings.extend(ms)
        check(len(r['logits']) == len(r['ref']) == n-1, 'length')
        check(all(map(math.isfinite, r['logits']+r['ref'])), 'nonfinite')
        # Index denotes the last page of a document. The final page is implicit.
        truth = {end for _, end in spans[key][:-1]}
        pred, ref = [{i for i, v in enumerate(r[k],1) if v >= 0} for k in ('logits','ref')]
        delta = max(abs(x-y) for x,y in zip(r['logits'],r['ref'],strict=True))
        check(len(pred ^ ref) <= r['max_flips'] <= n-1, 'flip count')
        check(math.isfinite(r['max_delta']) and delta <= r['max_delta']+1e-12, 'max delta')
        rows.append(dict(case=key,pages=n,positions=n-1,median_ms=r['median_ms'],
                         last_delta=delta,last_flips=len(pred ^ ref),cuts=sorted(pred),
                         tp=len(pred & truth),tn=n-1-len(pred | truth),
                         fp=len(pred - truth),fn=len(truth - pred)))
    check(data['same_decisions'] is all(r['max_flips']==0 for r in data['rows']), 'summary')
    return dict(rows=rows,observations=len(timings),median_ms=statistics.median(timings),
                max_recorded_delta=max(r['max_delta'] for r in data['rows']),
                totals={k:sum(r[k] for r in rows) for k in ('positions','last_flips','tp','tn','fp','fn')})


def replay(data, archive):
    import io
    import numpy as np
    import onnxruntime as ort
    src = ''.join(json.loads((ROOT/'benchmarks/credit-t4.ipynb').read_text())['cells'][-1]['source'])
    expected = ast.literal_eval(next(s[6:] for s in src.splitlines() if s.startswith('files=')))
    with zipfile.ZipFile(archive) as z:
        check(sorted(z.namelist())==sorted(expected), 'file list')
        for name,digest in expected.items():
            check(hashlib.sha256(z.read(name)).hexdigest()==digest, name)
        check(expected['packet11-fp32.onnx']==data['sha256'], 'model')
        opts = ort.SessionOptions()
        opts.intra_op_num_threads, opts.inter_op_num_threads = 2, 1
        session = ort.InferenceSession(z.read('packet11-fp32.onnx'),opts,providers=['CPUExecutionProvider'])
        diffs = {}
        for r in data['rows']:
            with np.load(io.BytesIO(z.read(r['case']+'.npz')),allow_pickle=False) as f:
                check(f['ref'].tolist()==r['ref'], 'reference '+r['case'])
                y = session.run(['logits'], {n:f[n] for n in ('pages','hints')})[0]
                check(y.shape==f['ref'].shape and np.isfinite(y).all(), 'ORT output')
                diffs[r['case']] = dict(max_delta=float(np.max(np.abs(y-f['ref']))),
                                        flips=int(((y>=0)!=(f['ref']>=0)).sum()))
    return dict(ort=ort.__version__,provider='CPUExecutionProvider',input_hashes=expected,
                replay_vs_packaged_ref=diffs)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--raw',type=Path,default=RAW)
    parser.add_argument('--zip',type=Path)
    args=parser.parse_args()
    raw=args.raw.read_bytes()
    data=json.loads(raw)
    result=verify(data)
    result['raw_sha256']=hashlib.sha256(raw).hexdigest()
    if args.zip:
        result['cpu_check']=replay(data,args.zip)
    print(json.dumps(result,indent=2))
