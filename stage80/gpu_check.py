"""Validate a user run against the embedded data, frozen training logs and CPU counts."""
from pathlib import Path
from hashlib import sha256
import base64,json,math,re,csv

ROOT=Path(__file__).resolve().parents[1]
R=ROOT/'records/80'
def verify(g):
    cells=json.loads((ROOT/'gpu79.ipynb').read_bytes())['cells']
    s=''.join(cells[2]['source'])
    packed=base64.b64decode(''.join(re.findall(r"^'([a-zA-Z0-9+/=]+)'$",s,re.M)),validate=True)
    if not packed or sha256(packed).hexdigest()!=g['input_sha256']:
        raise ValueError('feature digest')
    record=json.loads((R.parent/'79/training.json').read_bytes())
    if (g['stage'],g['device'],g['train'],g['dev'],g['precision'],g['warmup'],g['repetitions'])!=(79,'cuda',2813,825,'float64',25,100):
        raise ValueError('run config')
    with (R.parent/'79/titles.csv').open() as f:
        counts=list(csv.DictReader(f))
    report={}
    for m,label in [('single','single'),('context','window')]:
        a=g[m]
        expected={r['group']:dict(correct=int(r['correct']),n=int(r['n'])) for r in counts if r['head']==m and r['group']!='repeat'}
        log=record[label]
        if a['test']!=expected or a['best_epoch']!=log['best'] or not math.isclose(a['dev_loss'],min(t[2] for t in log['epochs']),abs_tol=1e-9):
            raise ValueError('training or test mismatch')
        if a['decision_diff']!=0 or not 0<=a['max_abs_diff']<1e-5 or not a['match']:
            raise ValueError('prediction discrepancy')
        if [x['batch'] for x in a['timing']]!=[1,71] or not all(0<x['p50_ms']<=x['p95_ms']<math.inf for x in a['timing']):
            raise ValueError('timing')
        report[m]=sum(r['correct'] for r in expected.values())
    if not g['both_match'] or not 0<g['peak_allocated_mib']<math.inf:
        raise ValueError('run incomplete')
    return report

if __name__=='__main__':
    print(verify(json.loads((R/'gpu79-result.json').read_bytes())))
