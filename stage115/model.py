"""Learn starts from horizontal ink profiles, geometry, OCR and frozen visual scores."""
from pathlib import Path
import math
import torch
from torch import nn

R = Path(__file__).resolve().parents[1]/"records/115"
HEADER = "number same back continued title signed repeat heading close front plan preview ref strict_number empty section legal prev_title".split()


def features(row, i):
    h, w = row["h"][i], row["window"][i]
    pages = row["visual"][i:i+2]
    if len(pages)!=2 or any(len(p["ink"])!=20 or len(p["geom"])!=9 for p in pages):
        raise ValueError("incomplete pair")
    ink = [v for p in pages for v in p["ink"]]
    geo = [v for p in pages for v in p["geom"][:7]]
    delta = [abs(a-b) for a,b in zip(geo[:7],geo[7:],strict=True)]
    scores = [row["prior78"][i]["start"],w["context"],w["single"],w["restored"],row["heads"][i]["title"]]
    if not all(0<=s<=1 for s in scores) or not math.isfinite(row["z"][i]):
        raise ValueError("invalid score")
    signal = [float(h[k]) for k in HEADER] + [float(bool(row["ocr"])),math.tanh(row["z"][i]/4)]
    x = ink+geo+delta+signal+[2*s-1 for s in scores]
    if not all(math.isfinite(v) for v in x):
        raise ValueError("invalid features")
    return x


class BoundaryNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.page = nn.Sequential(nn.Conv1d(1,6,3,padding=1),nn.GELU(),
                                  nn.AvgPool1d(4),nn.Flatten(),nn.Linear(30,8),nn.Tanh())
        self.head = nn.Sequential(nn.Linear(70,24),nn.Tanh(),nn.Dropout(.15),nn.Linear(24,1))

    def forward(self,x):
        a,b = self.page(x[:,:40].reshape(-1,1,20)).reshape(-1,2,8).unbind(1)
        return self.head(torch.cat([a,b,(a-b).abs(),x[:,40:]],1)).flatten()


def load(path=R/"network.pt"):
    models=[]
    for weights in torch.load(path,weights_only=True,map_location="cpu"):
        m=BoundaryNet()
        m.load_state_dict(weights)
        models.append(m.eval())
    if len(models)!=5:
        raise ValueError("missing model")
    return models


@torch.inference_mode()
def score(models,row):
    if not row["z"]:
        return []
    x=torch.tensor([features(row,i) for i in range(len(row["z"]))],dtype=torch.float32)
    logits=torch.stack([m(x) for m in models])
    if not torch.isfinite(logits).all():
        raise ValueError("nonfinite")
    p=logits.sigmoid()
    return [(round(float(a),7),round(float(b),7),round(float(c),7))
            for a,b,c in zip(p.mean(0),p.amin(0),p.amax(0),strict=True)]
