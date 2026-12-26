"""Train on proposal errors. At inference, use no source IDs or labels as features."""
from collections import defaultdict
import json
import torch
from torch import nn
from stage84.data import examples, TRAIN, TUNE, CAL, R
from stage95.risk import vector

MODEL = R / '99/model.json'
FLAGS = ('prior_warning','model_disagreement','unresolved_title','consent_scope',
         'primary_conflict','scan_heading','two_heads_disagree','context_inside',
         'unnumbered_split','sequence_conflict')
HEAD = ('same','back','continued','title','signed','close','heading','number','legal',
        'section','strict_number','plan','prev_title')


def features(row, i):
    prev, curr = [row['visual'][j]['geom'] for j in (i,i+1)]
    b = row.get('safe',row['new'])[i]
    h = row['h'][i]
    return vector(row,i) + [float(k in b['flags']) for k in FLAGS] + [
        float(h[k]) for k in HEAD] + curr[:7] + [
        abs(x-y) for x,y in zip(prev[:7],curr[:7],strict=True)]


def matrix(tags):
    groups = defaultdict(list)
    x, y = [], []
    for tag,r,truth in examples(tags):
        for i,t in enumerate(truth):
            groups[tag,r['group']].append(len(x))
            x.append(features(r,i))
            y.append(float(t!=r.get('safe',r['new'])[i]['split']))
    return torch.tensor(x,dtype=torch.float32),torch.tensor(y),list(groups.values())


def net(size):
    return nn.Sequential(nn.Linear(size,16),nn.Tanh(),nn.Linear(16,1))


def recall_counts(logits,y,groups):
    found = 0
    for ids in groups:
        k = len(ids)//5
        chosen = logits[ids].argsort(descending=True,stable=True)[:k]
        found += int(y[ids][chosen].sum())
    return dict(n=len(y),errors=int(y.sum()),found=found,miss=int(y.sum())-found)


def fit():
    torch.manual_seed(100)
    torch.set_num_threads(1)
    # Ensure different issuer partitions even if later data files are changed.
    list(examples(TRAIN+TUNE+CAL))
    x,y,groups=matrix(TRAIN)
    u,v,valid=matrix(TUNE)
    model=net(x.size(1))
    opt=torch.optim.AdamW(model.parameters(),lr=.012,weight_decay=.035)
    best=None
    curve=[]
    for epoch in range(1,121):
        opt.zero_grad(set_to_none=True)
        z=model(x).flatten()
        bce=nn.functional.binary_cross_entropy_with_logits(z,y)
        losses=[]
        for ids in groups:
            # Penalize missed errors against the strongest correct competitors.
            pos=z[ids][y[ids]==1]
            neg=z[ids][y[ids]==0]
            if pos.numel() and neg.numel():
                hard=neg.topk(min(len(neg),max(1,len(ids)//5))).values
                losses.append(nn.functional.softplus(hard[None,:]-pos[:,None]).mean())
        loss=bce+.45*torch.stack(losses).mean()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            pred=model(u).flatten()
            val=float(nn.functional.binary_cross_entropy_with_logits(pred,v))
            missed=recall_counts(pred,v,valid)['miss']
            curve.append([epoch,round(loss.item(),7),missed,round(val,7)])
            if best is None or (missed,val)<best:
                best=(missed,val)
                chosen=epoch
                state={k:t.tolist() for k,t in model.state_dict().items()}
    model.load_state_dict({k:torch.tensor(t) for k,t in state.items()})
    splits={}
    with torch.no_grad():
        for name,(a,b,c) in [('train',(x,y,groups)),('selection',(u,v,valid)),('check',matrix(CAL))]:
            splits[name]=recall_counts(model(a).flatten(),b,c)
    MODEL.write_text(json.dumps(dict(d=x.size(1),state=state)))
    log=dict(epoch=chosen,splits=splits,curve=curve)
    (MODEL.parent/'train.json').write_text(json.dumps(log,indent=2))
    print(chosen,splits)


def load():
    cfg=json.loads(MODEL.read_bytes())
    model=net(cfg['d'])
    model.load_state_dict({k:torch.tensor(t) for k,t in cfg['state'].items()})
    return model.eval()


@torch.inference_mode()
def risks(row,model):
    if not row['z']:
        return []
    x=torch.tensor([features(row,i) for i in range(len(row['z']))])
    out=model(x).flatten().sigmoid()
    if not torch.isfinite(x).all() or not torch.isfinite(out).all():
        raise ValueError("invalid input or rank score")
    return out.tolist()


if __name__=='__main__':
    fit()
