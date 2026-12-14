"""Re-run the uploaded training loop with the stage-05 weights and inputs."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import platform

import torch
import torchvision
from tools.checks import fixtures
from tools.check_dataset import unpack
from tools.recheck_dataset import image_payload
from tools.check_train import check_loops, transfer
from data.pairs import check_split, make_pairs
from data.sampling import unique_train, sample_batch
from data.page_dataset import PagePairDataset, make_loader
from models.boundary import BoundaryNet, boundary_loss
from training import train

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'records/05'


def main(path):
    report=json.loads((FOLDER/'submission.json').read_text())
    files={**report['previous'],'training/train.py':report['source_sha256']}
    assert set(files)=={'data/pairs.py','data/sampling.py','data/page_dataset.py','models/boundary.py','training/train.py'}
    assert all(sha256((ROOT/k).read_bytes()).hexdigest()==v for k,v in files.items())
    torch.set_num_threads(2)
    torch.manual_seed(14)
    passed=check_loops(vars(train),boundary_loss,BoundaryNet)
    assert passed==report['tests']
    replay=transfer(vars(train),unpack(*image_payload()),globals(),path)
    expected=report['transfer']
    assert {k:v for k,v in expected.items() if k!='runs'}=={k:v for k,v in replay.items() if k!='runs'}
    stats=[]
    for mode in ('single','pair'):
        assert len(expected['runs'][mode])==2
        for before,after in zip(expected['runs'][mode],replay['runs'][mode]):
            for k in ['lr','steps','changed','diagnostics']:
                assert before[k]==after[k]
            x,y=[t['development_logits'] for t in (before,after)]
            assert len(x)==len(y)==65
            stats.append(dict(mode=mode,changed=after['changed'],
                max_logit_delta=max(abs(a-b) for a,b in zip(x,y)),
                max_loss_delta=max(abs(before[k]-after[k]) for k in ['train_loss','development_loss']),
                decisions_changed=sum((a>=0)!=(b>=0) for a,b in zip(x,y))))
    print(stats)
    assert all(d['max_logit_delta']<1e-5 and d['max_loss_delta']<1e-5 and d['decisions_changed']==0 for d in stats)
    out=dict(python=platform.python_version(),torch=str(torch.__version__),torchvision=str(torchvision.__version__),
             synthetic=True,hashes=files,tests=passed,comparison=stats,transfer=replay)
    (FOLDER/'recheck.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--weights',type=Path,default=ROOT/'resnet18-f37072fd.pth')
    main(parser.parse_args().weights)
