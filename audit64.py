"""Replay locked measurements without any model or original PDF."""
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import sys
from audit59 import validate
from audit60 import table, measure, rows, times
from stage64.calibrate import apply, metrics

R = Path(__file__).resolve().parent/'records/64'


def spec():
    raw=(R/'plan.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!='7f3e71573a712f620c9d615dd4fcdb59a43ac1800e879eead4e576555555b64b':
        raise ValueError("source plan altered")
    s=json.loads(raw)
    validate(s)
    return s


def jobs():
    s=spec()
    for variant in ('original','repeat','reordered','jpeg'):
        for i,g in enumerate(s['packets'],1):
            if len(g)==1 and variant=='reordered':
                continue
            yield variant,i,s,(g[1:]+g[:1] if variant=='reordered' else g)
