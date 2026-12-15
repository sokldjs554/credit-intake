"""Rebuild the six saved-input classifiers and verify the uploaded recovery scores."""
from hashlib import sha256
from pathlib import Path
import json,platform
import torch
from models import recovery
from models.footer import parse_footer,footer_features,fuse
from models.boundary import boundary_loss
from data.sampling import sample_batch
from training.train import train_epoch
from evaluation.audit import packet_exact,paired_change,passes_gate
from tools.evaluate_holdout import grade,metrics
from tools.check_recovery import verify_recovery,compare_recovery

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'records/09'


def replay():
    report=json.loads((DIR/'submission.json').read_text())
    assert sha256((ROOT/'models/recovery.py').read_bytes()).hexdigest()==report['source_sha256']
    assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in report['inputs'].items())
    tests=verify_recovery(vars(recovery),parse_footer,footer_features)
    assert report['tests']==tests
    torch.set_num_threads(1)
    old=json.loads((ROOT/'records/08/results.json').read_text())
    base={k:{s:run['hybrid']['logits'] for s,run in item['runs'].items()} for k,item in old['conditions'].items()}
    heads=[]
    def capture(model,*args):
        loss=train_epoch(model,*args)
        heads.append(model)
        return loss
    train=ROOT/'records/07'
    result=compare_recovery(vars(recovery),dict(globals(),train_epoch=capture),
        json.loads((train/'inputs.json').read_text()),(train/'features.f32').read_bytes(),
        json.loads((DIR/'inputs.json').read_text()),(DIR/'features.f32').read_bytes(),base)
    delta=0.
    n=0
    order=[]
    for cond,data in result.items():
        prior=report['results'][cond]
        assert prior['means']==data['means'] and prior['ocr_rule']==data['ocr_rule']
        for seed,runs in data['runs'].items():
            for mode,run in runs.items():
                ref=prior['runs'][seed][mode]
                for k in ('paired','before','review_simulation'):
                    assert run[k]==ref[k]
                picks=[list(a) for a in run['selected']]
                assert sorted(picks)==sorted(ref['selected'])
                if picks!=ref['selected']:order.append([cond,seed,mode])
                assert len(ref['logits'])==len(run['logits'])==132
                for a,b in zip(ref['logits'],run['logits']):
                    delta=max(delta,abs(a-b))
                    assert (a>=0)==(b>=0)
                    n+=1
    assert n==6336 and delta<1e-5 and len(heads)==6
    digest=lambda model:sha256(b''.join(t.detach().numpy().tobytes() for t in model.parameters())).hexdigest()
    models={(s,mask):head for (s,mask),head in zip([(s,m) for s in [14,37,83] for m in [False,True]],heads)}
    hashes={f'{s}-{mask}':digest(head) for (s,mask),head in models.items()}
    summary=dict(source_sha256=report['source_sha256'],tests=tests,python=platform.python_version(),
        torch=str(torch.__version__),matched=n,max_logit_difference=delta,order_changes=order,head_sha256=hashes,
        development={k:v['means'] for k,v in result.items()})
    print('matched',n,'maximum delta',delta,'order changes',order)
    return summary,models


if __name__=='__main__':
    stats,_=replay()
    (DIR/'recheck.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2)+'\n')
