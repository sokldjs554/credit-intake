"""No external test inputs in fitting. All variants use identical training pairs."""
import json
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset

from .model import Boundary, pair_text, ink
from .data import job_list, sha
from .calibrate import fit, metrics, apply
from stage63.policy import HEADING, REFERENCE

MODES = ('text','cnn','vit','cnn_text','vit_text','fusion','uniform')


def dataset(root, split):
    imgs, strings, alt, pairs, counts, docs = [], [], [], [], Counter(), []
    raw = []
    for num,(meta,_,_) in enumerate(job_list()):
        if meta['split'] != split:
            continue
        with np.load(root/'features64'/f'{num:03}.npz',allow_pickle=False) as f:
            info,t,u,n = json.loads(f['info'].tobytes())
            if info!=meta or len(t)!=sum(d['pages'] for d in meta['docs']):
                raise ValueError("wrong cache")
            x = f['images']
            if x.shape != (len(t),80,64) or len(t)!=len(u):
                raise ValueError("bad shape")
        start = len(imgs)
        pos = start
        for d in meta['docs']:
            docs.append((pos, pos+d['pages']-1,d['issuer']))
            for j in range(pos, pos+d['pages']-1):
                pairs.append((j,j+1,0))
            if pos>start:
                pairs.append((pos-1,pos,1))
            pos += d['pages']
        imgs.extend(x)
        strings.extend(t)
        alt.extend(u)
        counts['ocr_pages'] += n
        counts['packets'] += 1
        counts['native_pairs'] += len(t)-1
    counts.update(docs=len(docs), multi=sum(i<j for i,j,_ in docs),pages=len(imgs))
    if split=='train':
        rng = random.Random(640)
        used = {(i,j) for i,j,_ in pairs}
        # Include one same-issuer and one cross-issuer boundary where possible.
        for first,last,org in docs:
            for same in [True,False]:
                choices = [i for i,_,other in docs if i!=first and (other==org)==same
                           and (last,i) not in used]
                if choices:
                    nxt = rng.choice(choices)
                    pairs.append((last,nxt,1))
                    used.add((last,nxt))
                    counts['same_added' if same else 'other_added'] += 1
    weights = []
    for i,j,y in pairs:
        a,b = strings[i],strings[j]
        repeated = len(a)>=6 and a[:6]==b[:6]
        reference = bool(REFERENCE.search(b[:55]))
        hard = not y and (repeated or reference or HEADING.match(b))
        counts['repeat_inside'] += int(not y and repeated)
        counts['reference_inside'] += int(not y and reference)
        counts['hard'] += int(bool(hard))
        weights.append(1.7 if hard else 1.)
        raw.append(dict(left=i,right=j,target=y,repeated=repeated,reference=reference,
                        hard=bool(hard)))
    counts['positive'] = sum(y for i,j,y in pairs)
    counts['pairs'] = len(pairs)
    counts['negative'] = len(pairs)-counts['positive']
    indices = torch.tensor([(i,j) for i,j,_ in pairs])
    x = ink(np.stack(imgs))[indices]
    def text(arr):
        return torch.from_numpy(np.stack([pair_text(arr[i],arr[j])for i,j,_ in pairs]))
    y = torch.tensor([v for _,_,v in pairs],dtype=torch.float32)
    w = torch.tensor(weights)
    for mask in (y==1,y==0):
        w[mask] *= len(w)*.5/w[mask].sum()
    return TensorDataset(x,text(strings),text(alt),y,w),dict(counts),raw


def train(root, out):
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    out.mkdir(exist_ok=True)
    ds, counts, pairs = dataset(root,'train')
    cal, stats, _ = dataset(root,'cal')
    report = dict(training=counts, calibration=stats, variants={})
    (out/'pairs.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in pairs))
    print(counts,stats,flush=True)
    for mode in MODES:
        torch.manual_seed(640)
        model = Boundary("fusion" if mode=="uniform" else mode)
        if mode=="uniform":
            images,u,v,y,_ = ds.tensors
            w = torch.ones_like(y)
            for mask in (y==1,y==0):
                w[mask] *= len(w)*.5/mask.sum()
            ds = TensorDataset(images,u,v,y,w)
        optimizer = torch.optim.AdamW(model.parameters(),lr=.0025,weight_decay=.02)
        rng = torch.Generator().manual_seed(1640)
        batches = DataLoader(ds,batch_size=96,shuffle=True,generator=torch.Generator().manual_seed(640))
        log = []
        for epoch in range(10):
            model.train()
            loss_sum = 0
            for images,nat,ocr,y,w in batches:
                inp = torch.where(torch.rand((len(y),1),generator=rng)<.45,ocr,nat)
                images = images*(.8+.4*torch.rand((len(y),2,1,1,1),generator=rng))
                optimizer.zero_grad(set_to_none=True)
                z = model(images,inp)
                loss = torch.nn.functional.binary_cross_entropy_with_logits(z,y,weight=w)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
                optimizer.step()
                loss_sum += loss.item()*len(y)
            log.append(round(loss_sum/len(ds),6))
        model.eval()
        with torch.inference_mode():
            x,n,t,y,_ = cal.tensors
            logits = torch.cat([model(x,n),model(x,t)]).tolist()
            labels = y.int().tolist()*2
        policy = fit(logits,labels)
        pred = [apply(z,policy) for z in logits]
        path = out/(mode+'.pt')
        torch.save(model.state_dict(),path)
        digest = sha(b''.join(v.detach().numpy().tobytes()for v in model.state_dict().values()))
        report['variants'][mode] = dict(loss=log,policy=policy,parameters=sum(
            v.numel() for v in model.parameters()),bytes=path.stat().st_size,digest=digest,
            raw=metrics([(r['raw'],y)for r,y in zip(pred,labels)]),
            calibrated=metrics([(r['p'],y)for r,y in zip(pred,labels)]),
            reviewed=sum(r['review'] for r in pred))
        print(mode,log[0],log[-1],flush=True)
        (out/'training.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    train(*map(Path,sys.argv[1:]))
