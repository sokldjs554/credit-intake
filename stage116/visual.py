"""Read physical page structure. No filenames, page indices or issuer identifiers."""
import torch
from torch import nn
from pathlib import Path

R=Path(__file__).resolve().parents[1]/'records/116'


def pages(pdf):
    import fitz
    from PIL import Image
    import numpy as np
    result=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        for p in doc:
            pix=p.get_pixmap(matrix=fitz.Matrix(550/p.rect.width,740/p.rect.height),colorspace=fitz.csGRAY)
            im=Image.frombytes('L',(pix.width,pix.height),pix.samples)
            result.append(np.asarray(im.resize((72,96),Image.Resampling.BOX)))
    return torch.from_numpy(np.stack(result)).float().neg().add(255).div(64).clamp(max=2).unsqueeze(1)


class Restart(nn.Module):
    """Shared convolutional encoder with separate start/end and packet reference."""
    def __init__(self):
        super().__init__()
        self.encoder=nn.Sequential(
            nn.Conv2d(1,8,5,stride=2,padding=2),nn.BatchNorm2d(8),nn.GELU(),
            nn.MaxPool2d(2),nn.Conv2d(8,12,3,padding=1),nn.BatchNorm2d(12),nn.GELU(),
            nn.MaxPool2d(2),nn.Conv2d(12,12,3,padding=1),nn.GELU(),
            nn.AdaptiveAvgPool2d((6,3)),nn.Flatten(),nn.Linear(216,24),nn.Tanh())
        self.cover=nn.Linear(24,1)
        self.end=nn.Linear(24,1)
        self.link=nn.Sequential(nn.Linear(74,20),nn.Tanh(),nn.Dropout(.15),nn.Linear(20,1))

    def forward(self,imgs,idx):
        h=self.encoder(imgs)
        a,b,ref=(h[idx[:,j]] for j in range(3))
        start=self.cover(b)
        end=self.end(a)
        z=self.link(torch.cat([a,b,abs(ref-b),start,end],1))
        return (z+start+end).flatten(),start.flatten(),end.flatten()


def indices(n):
    return torch.tensor([[j-1,j,0] for j in range(1,n)],dtype=torch.long).reshape(-1,3)


def load(path=R/'visual.pt'):
    nets=[]
    for state in torch.load(path,map_location='cpu',weights_only=True):
        net=Restart()
        net.load_state_dict(state)
        nets.append(net.eval())
    if len(nets)!=3:
        raise ValueError('invalid ensemble')
    return nets


@torch.inference_mode()
def predict(models,ims):
    if len(ims)==1:
        return []
    idx=indices(len(ims))
    z=torch.stack([torch.stack(m(ims,idx),dim=1) for m in models]).sigmoid()
    if not torch.isfinite(z).all():
        raise ValueError('nonfinite visual score')
    return [dict(v=round(float(a),6),cover=round(float(b),6),end=round(float(c),6),
                 vmin=round(float(q.min()),6),vmax=round(float(q.max()),6))
            for (a,b,c),q in zip(z.mean(0),z[:,:,0].T,strict=True)]
