"""Reproduce submitted classifier runs without re-fitting on unseen packets."""
from hashlib import sha256
from pathlib import Path
import json, platform
import torch
from tools.check_footer import check_footer, compare
from data.sampling import sample_batch
from evaluation.review import score, select_review
from training.train import train_epoch, evaluate
from models.boundary import boundary_loss
from models import footer

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'records/07'


def train_and_verify():
    report=json.loads((FOLDER/'submission.json').read_text())
    assert sha256((ROOT/'models/footer.py').read_bytes()).hexdigest()==report['source_sha256']
    for name,token in report['previous'].items():
        assert sha256((ROOT/name).read_bytes()).hexdigest()==token
    torch.set_num_threads(1)
    passed=check_footer(vars(footer))
    assert passed==report['tests']
    heads=[]
    def capture(model,*args):
        if len(heads)==0 or model is not heads[-1]:
            heads.append(model)
        return evaluate(model,*args)
    result=compare(vars(footer),json.loads((FOLDER/'inputs.json').read_text()),
                   (FOLDER/'features.f32').read_bytes(),dict(globals(),evaluate=capture))
    assert len(heads)==9
    maximum=0.
    n=0
    order_changes=[]
    for seed,runs in result['runs'].items():
        for mode,run in runs.items():
            old=report['result']['runs'][seed][mode]
            for key in ('before','review_simulation','unique_errors','selected'):
                current=json.loads(json.dumps(run[key]))
                if key=='selected' and current!=old[key]:
                    assert sorted(current)==sorted(old[key])
                    order_changes.append(dict(seed=seed,mode=mode,submitted=old[key],local=current))
                else:
                    assert current==old[key]
            assert len(old['logits'])==len(run['logits'])==65
            for a,b in zip(run['logits'],old['logits']):
                assert (a>=0)==(b>=0) and abs(a-b)<1e-5
                maximum=max(maximum,abs(a-b))
                n+=1
            for k in ['train_loss','dev_loss']:
                assert abs(old[k]-run[k])<1e-5
    for k in ('rule','means','ocr_correct','meets_development_criterion'):
        assert result[k]==report['result'][k]
    assert n==780
    print('decisions matched',n,'max delta',maximum)
    record=dict(python=platform.python_version(),torch=str(torch.__version__),source_sha256=report['source_sha256'],
                matched_decisions=n,order_changes=order_changes,max_logit_delta=maximum,tests=passed,result=result)
    return record,{(s,m):h for (s,m),h in zip([(s,m) for s in [14,37,83] for m in ['single','pair','hybrid']],heads)}


if __name__=='__main__':
    result,_=train_and_verify()
    (FOLDER/'recheck.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
