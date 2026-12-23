"""Frozen manifest for scoring only."""
from pathlib import Path
import json
import hashlib
from audit59 import validate

R=Path(__file__).resolve().parents[1]/'records/65'


def spec():
    data=(R/'plan.json').read_bytes()
    if hashlib.sha256(data).hexdigest()!='4f8e27b5e8e3fa23543ad8a23e51ae93eb18af46399af383ff9a173b8f39cce2':
        raise ValueError('altered evaluation plan')
    s=json.loads(data)
    if validate(s)!=111 or len(set(s['issuers']))!=16:
        raise ValueError('missing pages or issuer')
    return s


def jobs():
    s=spec()
    for v in ('original','repeat','reordered','jpeg'):
        for i,g in enumerate(s['packets'],1):
            if len(g)==1 and v=='reordered':
                continue
            yield v,i,s,g[1:]+g[:1] if v=='reordered' else g


def accept(old,new):
    return (new['multi_exact']>old['multi_exact'] and new['multi_hit']>old['multi_hit']
            and new['exact_docs']>=old['exact_docs'] and new['fp']<=old['fp']
            and new['fn']<=old['fn'] and new['silent']==new['silent_fp']==0
            and new['review']*10<=3*new['edges'])
