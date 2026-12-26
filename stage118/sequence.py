"""Learn sequence context across all page pairs, without consuming 2D training predictions."""
import torch
from torch import nn
from pathlib import Path
from stage115.model import features

R=Path(__file__).resolve().parents[1]/'records/118'


class Context(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed=nn.Sequential(nn.Linear(86,32),nn.Tanh(),nn.Dropout(.20))
        self.gru=nn.GRU(32,16,bidirectional=True,batch_first=True)
        self.start=nn.Linear(32,1)

    def forward(self,x,lengths):
        from torch.nn.utils.rnn import pack_padded_sequence,pad_packed_sequence
        packed=pack_padded_sequence(self.embed(x),lengths,batch_first=True,enforce_sorted=False)
        hidden,_=self.gru(packed)
        return self.start(pad_packed_sequence(hidden,batch_first=True)[0]).squeeze(-1)


def tensor(r):
    return torch.tensor([features(r,i) for i in range(len(r['z']))],dtype=torch.float32)


def load():
    nets=[]
    for state in torch.load(R/'context.pt',map_location='cpu',weights_only=True):
        m=Context()
        m.load_state_dict(state)
        nets.append(m.eval())
    if len(nets)!=3:raise ValueError('weights')
    return nets


@torch.inference_mode()
def predict(nets,row):
    x=tensor(row)
    if not len(x):return []
    v=torch.stack([m(x.unsqueeze(0),[len(x)])[0].sigmoid() for m in nets])
    if not torch.isfinite(v).all():raise ValueError('network scores')
    return [[round(float(q),6) for q in s] for s in v.T]
