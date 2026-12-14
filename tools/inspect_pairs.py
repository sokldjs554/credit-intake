"""Audit stage 5 predictions on the development packets. No threshold tuning."""
from pathlib import Path
import argparse
from collections import Counter
import json
import torch
from data.pairs import make_pairs,check_split
from data.sampling import sample_batch,unique_train
from data.page_dataset import PagePairDataset,make_loader
from models.boundary import BoundaryNet,boundary_loss
from training import train
from tools.check_train import prepare_inputs,load_backbone
from tools.checks import fixtures
from tools.check_dataset import unpack
from tools.recheck_dataset import image_payload
from tools.recheck_train import FOLDER, ROOT


def dev_rows():
    rows=[]
    for i,g in enumerate(fixtures()[6:],1):
        for j,(a,b,y,relation) in enumerate(make_pairs(g),2):
            l,r=g[j-2],g[j-1]
            rows.append(dict(packet=f'P{i:02}',page=j,left=a,right=b,target=y,relation=relation,
                             left_kind=l['kind'],right_kind=r['kind']))
    return rows


def decompose(path):
    torch.set_num_threads(2)
    torch.manual_seed(14)
    batches,dev,_=prepare_inputs(unpack(*image_payload()),globals())
    model=BoundaryNet(use_pair=True)
    model.encoder.load_state_dict(load_backbone(path),strict=True)
    torch.nn.init.zeros_(model.head.weight)
    torch.nn.init.zeros_(model.head.bias)
    for phase,lr in enumerate([.001,.0001]):
        train.configure_training(model,bool(phase))
        opt=torch.optim.SGD([p for p in model.parameters() if p.requires_grad],lr=lr)
        train.train_epoch(model,batches[phase],opt,boundary_loss,torch.device('cpu'))
    pieces=[]
    def read_head(module,args):
        x=args[0]
        parts=(x*module.weight).reshape(len(x),4,512).sum(dim=2)
        pieces.extend(torch.cat([parts,module.bias.expand(len(x),1)],dim=1).tolist())
    hook=model.head.register_forward_pre_hook(read_head)
    try:
        _,logits=train.evaluate(model,dev,boundary_loss,torch.device('cpu'))
    finally:
        hook.remove()
    original=json.loads((FOLDER/'submission.json').read_text())['transfer']['runs']['pair'][-1]['development_logits']
    rows=dev_rows()
    assert len(rows)==len(pieces)==len(original)==len(logits)
    for r,z,parts,submitted in zip(rows,logits.tolist(),pieces,original):
        assert abs(z-submitted)<1e-5 and abs(sum(parts)-z)<1e-5 and (z>=0)==(submitted>=0)
        r.update(logit=submitted,parts=dict(zip(['left','right','absolute_difference','product','bias'],parts)))
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--weights',type=Path,default=ROOT/'resnet18-f37072fd.pth')
    rows=decompose(parser.parse_args().weights)
    (FOLDER/'parts.json').write_text(json.dumps(rows,indent=2)+'\n')
    unique={(r['left'],r['right']):r for r in rows}
    counts=Counter((r['left'],r['right']) for r in rows)
    for k,r in unique.items():
        if r['relation']=='same_type' or (not r['target'] and r['logit']>=0):
            print(r['packet'],r['page'],r['relation'],counts[k],round(r['logit'],6),[round(x,5) for x in r['parts'].values()])
