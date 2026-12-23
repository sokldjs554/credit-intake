"""Frozen manifest for scoring only."""
from pathlib import Path
import json
import hashlib
from audit59 import validate

R=Path(__file__).resolve().parents[1]/'records/66'


def spec():
    data=(R/'plan.json').read_bytes()
    if hashlib.sha256(data).hexdigest()!='6697a04caffdb979a5a5663af4d109fff5bfdbc6d38592fdb32ee3a0ba23aed3':
        raise ValueError('altered evaluation plan')
    s=json.loads(data)
    if validate(s)!=141 or len(set(s['issuers']))!=20:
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
    return (new['multi_exact']>=old['multi_exact'] and new['multi_hit']>=old['multi_hit']
            and new['exact_docs']>=old['exact_docs'] and new['fp']<=old['fp']
            and new['fn']<=old['fn'] and new['silent']==new['silent_fp']==0
            and new['review']*10<=3*new['edges'])
