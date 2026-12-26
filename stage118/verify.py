"""Re-run feature networks and verify fixed comparisons. Pixel CNN replay requires PDFs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import torch
from stage110.audit import read
from stage115.run import predict
from stage116.verify import decisions
from stage117.verify import main as verify_earlier
from . import plan, audit, run, sequence


def main():
    verify_earlier()
    torch.set_num_threads(1)
    nets=sequence.load()
    with TemporaryDirectory() as temp:
        out=Path(temp)/'predictions.jsonl'
        predict(plan.R/'new/trace.jsonl',out,True)
        if decisions(out)!=decisions(plan.R/'new/inference.jsonl'):
            raise ValueError('logit replay mismatch')
    for name in ('dev94','dev100','dev105','external','trial','second','third','new'):
        d=plan.R/name
        for r,q in zip(read(run.trace(name,d)),read(d/'sequence.jsonl'),strict=True):
            predicted=sequence.predict(nets,r)
            if (r['group'],r['packet'])!=(q['group'],q['packet']) or not torch.allclose(
                    torch.tensor(predicted),torch.tensor(q['scores']),rtol=0,atol=2e-6):
                raise ValueError('sequence replay mismatch '+name)
        audit.report(name,d)


if __name__=='__main__':
    main()
