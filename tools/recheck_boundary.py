"""Recheck stage 4 unchanged, then exercise both branches independently."""
import json
import platform
from pathlib import Path
from hashlib import sha256

import torch
import torchvision
from models import boundary
from data import pairs, sampling, page_dataset
from tools.checks import fixtures
from tools.check_dataset import unpack
from tools.recheck_dataset import image_payload
from tools.check_boundary import verify_boundary

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT/'records/04'


def probe(paired, batch):
    model = boundary.BoundaryNet(use_pair=paired)
    x,y,target = batch
    for n in (1,3,8):
        model.eval()
        with torch.no_grad():
            z = model(x[:n],y[:n])
            assert z.shape == (n,) and torch.isfinite(z).all()
    x,y = [v[:3].clone().requires_grad_() for v in (x,y)]
    model.train()
    loss = boundary.boundary_loss(model(x,y),target[:3])
    loss.backward()
    def ok(grad):
        return grad is not None and bool(grad.isfinite().all()) and bool(grad.abs().sum()>0)
    assert (ok(x.grad) if paired else x.grad is None) and ok(y.grad)
    assert all(ok(p.grad) for p in (model.encoder.conv1.weight,model.head.weight))
    return dict(parameters=sum(p.numel() for p in model.parameters()),checked_sizes=[1,3,8],
                left_grad=ok(x.grad), right_grad=ok(y.grad), cnn_and_head_grad=True)


def main():
    report = json.loads((RECORD/'submission.json').read_text())
    files = {f'data/{name}':digest for name,digest in report['previous'].items()}
    files['models/boundary.py'] = report['source_sha256']
    assert set(files)=={'data/pairs.py','data/sampling.py','data/page_dataset.py','models/boundary.py'}
    for path,digest in files.items():
        assert sha256((ROOT/path).read_bytes()).hexdigest() == digest
    torch.set_num_threads(2)
    torch.manual_seed(report['seed'])
    images = unpack(*image_payload())
    raw = [p for group in fixtures() for p in pairs.make_pairs(group)]
    rows = sampling.sample_batch(sampling.unique_train(raw),8,report['seed'])
    batch = next(iter(page_dataset.make_loader(page_dataset.PagePairDataset(rows,images),8)))
    torch.manual_seed(report['seed'])
    tests,summary = verify_boundary(vars(boundary),batch)
    assert tests==report['tests'] and summary==report['summary']
    extra = {key:probe(flag,batch) for key,flag in [('single',False),('pair',True)]}
    print(extra)
    record = dict(python=platform.python_version(),torch=str(torch.__version__),torchvision=str(torchvision.__version__),
                  hashes=files,synthetic=True,tests=tests,summary=summary,extra=extra,
                  seed=report['seed'],optimizer_steps=0, weights=None)
    (RECORD/'recheck.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    main()
