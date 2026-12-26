"""Separate issuer groups for fitting and epoch selection. Gold is never a feature."""
import copy
import json
import torch
from torch.nn import functional as F
from stage84.data import TRAIN, TUNE, CAL, DEV, examples
from .model import R, BoundaryNet, features


def dataset(tags):
    x,y=[],[]
    for tag,r,answers in examples(tags):
        for i,label in enumerate(answers):
            x.append(features(r,i))
            y.append(label)
    return torch.tensor(x,dtype=torch.float32),torch.tensor(y,dtype=torch.float32)


def fit(out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    list(examples(TRAIN+TUNE+CAL+DEV))
    x,y=dataset(TRAIN+TUNE+CAL)
    u,v=dataset(DEV)
    runs=[]
    weights=[]
    for seed in range(111,116):
        torch.manual_seed(seed)
        m=BoundaryNet()
        optimizer=torch.optim.AdamW(m.parameters(),lr=.006,weight_decay=.03)
        best=float("inf")
        trace=[]
        for epoch in range(1,51):
            m.train()
            for idx in torch.randperm(len(x)).split(128):
                optimizer.zero_grad(set_to_none=True)
                loss=F.binary_cross_entropy_with_logits(m(x[idx]),y[idx])
                loss.backward()
                torch.nn.utils.clip_grad_norm_(m.parameters(),3,error_if_nonfinite=True)
                optimizer.step()
            with torch.no_grad():
                m.eval()
                a=F.binary_cross_entropy_with_logits(m(x),y).item()
                logits=m(u)
                b=F.binary_cross_entropy_with_logits(logits,v).item()
                trace.append([epoch,a,b,int(((logits>0)!=v).sum())])
                if b<best:
                    best,chosen,state=b,epoch,copy.deepcopy(m.state_dict())
        print(seed,trace[chosen-1],flush=True)
        runs.append(dict(seed=seed,epoch=chosen,curve=trace))
        weights.append(state)
    out.mkdir(parents=True,exist_ok=True)
    torch.save(weights,out/"network.pt")
    info=dict(fit=TRAIN+TUNE+CAL,selection=DEV,edges=len(y),starts=int(y.sum()),
              validation=len(v),validation_starts=int(v.sum()),members=runs)
    (out/"training.json").write_text(json.dumps(info,indent=2)+"\n")


if __name__=="__main__":
    import sys
    from pathlib import Path
    fit(Path(sys.argv[1]))
