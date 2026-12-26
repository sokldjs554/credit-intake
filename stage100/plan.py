"""Precommitted holdout, never passed to a predictor."""
from pathlib import Path
from hashlib import sha256
import json,csv
from audit59 import validate

R=Path(__file__).resolve().parents[1]/'records/100'
VARIANTS=('original','reordered','jpeg','low','skew')


def spec():
    b=(R/'plan.json').read_bytes()
    if sha256(b).hexdigest()!='42b311ce896fef2a7d2ea6563f5c05f4073199120978f5f4689aa4782020872a':
        raise ValueError('changed plan')
    s=json.loads(b)
    if validate(s)!=44 or len(set(s['issuers']))!=7:
        raise ValueError('invalid sample')
    with (R.parent/'64/splits.csv').open(encoding='utf8') as f:
        seen={r['issuer'].replace(' ','') for r in csv.DictReader(f)}
    for stage in ('65','66','66b','67','68','68b','69','70','71','71b','71c','72','72b','73','74','75','76','77','78','79','79b','80','80b','81','81b','81c','82','82b','86','86b','86c','94'):
        seen.update(k.replace(' ','') for k in json.loads((R.parent/stage/'plan.json').read_bytes())['issuers'])
    for issuer,keys in zip(s['issuers'],s['packets'],strict=True):
        if issuer.replace(' ','') in seen or any(s['docs'][k]['issuer']!=issuer for k in keys):
            raise ValueError('issuer collision')
    if len(s['docs'])!=31 or len(s['packets'])!=7:
        raise ValueError('form count')
    return s


def jobs():
    s=spec()
    for v in VARIANTS:
        for i,g in enumerate(s['packets'],1):
            if len(g)==1 and v=='reordered':
                continue
            yield v,i,s,g[1:]+g[:1] if v=='reordered' else g
