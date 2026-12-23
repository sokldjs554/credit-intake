"""Precommitted holdout, never passed to a predictor."""
from pathlib import Path
from hashlib import sha256
import json,csv
from audit59 import validate

R=Path(__file__).resolve().parents[1]/'records/67'
VARIANTS=('original','repeat','reordered','jpeg','low','skew')


def spec():
    b=(R/'plan.json').read_bytes()
    if sha256(b).hexdigest()!='9b6ad450a796f5f541748cda82170ab28be79b02f1899f81cf4ee1fc2f6d73df':
        raise ValueError('changed plan')
    s=json.loads(b)
    if validate(s)!=251 or len(set(s['issuers']))!=26:
        raise ValueError('invalid sample')
    with (R.parent/'64/splits.csv').open(encoding='utf8') as f:
        seen={r['issuer'].replace(' ','') for r in csv.DictReader(f)}
    for stage in ('65','66','66b'):
        seen.update(k.replace(' ','') for k in json.loads((R.parent/stage/'plan.json').read_bytes())['issuers'])
    for issuer,keys in zip(s['issuers'],s['packets'],strict=True):
        if issuer in seen or any(s['docs'][k]['issuer']!=issuer for k in keys):
            raise ValueError('issuer collision')
    return s


def jobs():
    s=spec()
    for v in VARIANTS:
        for i,g in enumerate(s['packets'],1):
            if len(g)==1 and v=='reordered':
                continue
            yield v,i,s,g[1:]+g[:1] if v=='reordered' else g
