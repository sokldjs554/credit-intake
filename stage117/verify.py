"""Verify score tables plus the learned logits from retained features."""
from tempfile import TemporaryDirectory
from pathlib import Path
import json
from stage115.run import predict
from stage116.verify import main as verify_earlier,decisions
from . import plan,audit
from .score_vision import score


def main():
    verify_earlier()
    with TemporaryDirectory() as temp:
        out=Path(temp)/'predictions.jsonl'
        predict(plan.R/'new/trace.jsonl',out,True)
        if decisions(out)!=decisions(plan.R/'new/inference.jsonl'):
            raise ValueError('logit replay mismatch')
    for name in ('dev94','dev100','dev105','external','trial','second','new'):
        audit.report(name,plan.R/name)
    if score()!=json.loads((plan.R/'vlm.json').read_bytes()):
        raise ValueError('VLM response audit failed')


if __name__=='__main__':
    main()
