"""Fit local and sequence ablations on identical padded PDF batches."""
import json
import random
import sys
from pathlib import Path
from collections import Counter
import numpy as np
import torch
from torch.nn.utils.rnn import pad_sequence
from torch.nn.functional import binary_cross_entropy_with_logits as bce
from .data import packets
from .model import Sequence,inputs
from .policy import fit
from stage64.data import sha


def sample(meta,x,t,u):
    truth=[]
    weights=[]
    for order,doc in enumerate(meta):
        n=doc['pages']
        if order:
            weights.append(1.)
            truth.append(1.)
        # Use actual number of preceding pages even for a one-page first form.
        truth.extend([0.]*(n-1))
        weights.extend([1.6 if doc.get('kind')=='application' or '신청서' in doc.get('title','') else 1.]*(n-1))
    if len(x)-1!=len(truth):
        raise ValueError('wrong annotation length')
    images,text=inputs(x,t)
    return images,text,inputs(x,u)[1],torch.tensor(truth),torch.tensor(weights)


def collect(root):
    groups={'train':[],'cal':[]}
    stats={s:Counter() for s in groups}
    for s,docs,x,t,u in packets(root):
        c=stats[s]
        c.update(docs=len(docs),pages=len(x),multi=sum(d['pages']>1 for d in docs))
        if len(x)<2:
            continue
        groups[s].append(sample(docs,x,t,u))
        c.update(packets=1,edges=len(x)-1,starts=len(docs)-1)
    return groups,stats


def batch(rows,rng=None,alt=False):
    x,t,u,y,w=zip(*rows)
    features=[(b if (rng.random()<.45 if rng else alt) else a) for a,b in zip(t,u)]
    lengths=torch.tensor([len(v) for v in y])
    return (torch.cat(x),pad_sequence(features,batch_first=True),lengths),torch.cat(y),torch.cat(w)


@torch.inference_mode()
def calibrate(model,cal):
    values=[]
    for alt in (False,True):
        seq,_,_=batch(cal,alt=alt)
        logits=model(*seq).split(seq[-1].tolist())
        values.extend((z.tolist(),r[3].tolist()) for z,r in zip(logits,cal))
    return fit(values)


def digest(model):
    return sha(b''.join(v.detach().numpy().tobytes() for v in model.state_dict().values()))


def train(root,out):
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    out.mkdir(exist_ok=True)
    data,stats=collect(root)
    print(stats,flush=True)
    log=dict(counts=stats,variants={})
    for name in ('local','sequence','uniform'):
        torch.manual_seed(650)
        rng=random.Random(650)
        net=Sequence(name!='local')
        opt=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.02)
        losses=[]
        items=list(data['train'])
        for epoch in range(16):
            rng.shuffle(items)
            net.train()
            total=0.
            for i in range(0,len(items),12):
                (x,t,lens),y,w=batch(items[i:i+12],rng)
                opt.zero_grad(set_to_none=True)
                z=net(x*(.85+.3*torch.rand(len(x),1,1,1)),t,lens)
                loss=bce(z,y,weight=(None if name=='uniform' else w),pos_weight=torch.tensor(2.))
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
                opt.step()
                total+=loss.item()*len(y)
            losses.append(round(total/stats['train']['edges'],6))
        net.eval()
        policy=calibrate(net,data['cal'])
        torch.save(net.state_dict(),out/(name+'.pt'))
        log['variants'][name]=dict(policy=policy,digest=digest(net),loss=losses,
            parameters=sum(p.numel() for p in net.parameters()))
        print(name,losses,policy,flush=True)
    (out/'training.json').write_text(json.dumps(log,indent=2)+'\n')


if __name__=='__main__':
    train(*map(Path,sys.argv[1:]))
