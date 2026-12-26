"""Fail on altered labels, missing runs, changed per-edge results, or drift in VLM scoring."""
import json,sys
from pathlib import Path
from importlib import import_module
from .audit import report,read,aligned
from . import plan,vlm_score,policy


def verify(deep=False):
    if deep:
        from .baseline import single
        from .calibrate import fit
        old=json.loads((plan.R/'calibration.json').read_bytes())
        if any(abs(a-b)>1e-5 for a,b in zip(old['weights'],fit()['weights'],strict=True)):
            raise ValueError('calibration drift')
    for k in ('117','118','119'):
        d=plan.R/('final' if k=='119' else 'dev'+k)
        report(k,d)
        for v,i,s,g,scores,row,prior in aligned(k,d):
            if deep and single(row)!=prior:raise ValueError('baseline drift')
            if k=='119' and v=='original' and i in (1,10):
                saved=json.loads((plan.R/f'example{i}.json').read_bytes())
                if policy.route(scores,row,prior)!=saved['boundaries']:raise ValueError('single PDF mismatch')
    for k,name,out in [('117','probe','dev-vlm'),('119','heldout','vlm')]:
        r=vlm_score.score(import_module('stage'+k+'.plan'),plan.R/(name+'.jsonl'))
        if r!=json.loads((plan.R/(out+'.json')).read_text()):raise ValueError('VLM score drift')
    print('replay complete')


if __name__=='__main__':
    verify('--deep' in sys.argv)
