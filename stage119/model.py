"""MobileNetV3 transfer. Supervise first and last pages separately from adjacent cuts."""
from pathlib import Path
from hashlib import sha256
import torch
from torch import nn

R=Path(__file__).resolve().parents[1]/'records/119'
SHA='047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'


def backbone(path):
    from torchvision.models import mobilenet_v3_small
    if not path.exists():
        torch.hub.download_url_to_file('https://download.pytorch.org/models/mobilenet_v3_small-047dcff4.pth',
                                       str(path),hash_prefix=SHA)
    if sha256(path.read_bytes()).hexdigest()!=SHA:raise ValueError('wrong backbone')
    model=mobilenet_v3_small()
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    model.eval()
    return model.features[:-1].requires_grad_(False),model.features[-1]


def pages(pdf):
    from PIL import Image
    import fitz,numpy as np
    pics=[]
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        for p in doc:
            pix=p.get_pixmap(matrix=fitz.Matrix(384/p.rect.width,512/p.rect.height),colorspace=fitz.csGRAY)
            im=Image.frombytes('L',(pix.width,pix.height),pix.samples)
            pics.append(np.asarray(im.resize((192,256),Image.Resampling.BOX)))
    x=torch.tensor(np.stack(pics)).unsqueeze(1)/255
    return (x-torch.tensor([.485,.456,.406])[:,None,None])/torch.tensor([.229,.224,.225])[:,None,None]


class PagePair(nn.Module):
    def __init__(self,last):
        super().__init__()
        self.last=last
        self.proj=nn.Sequential(nn.AdaptiveAvgPool2d((3,1)),nn.Flatten(),nn.LayerNorm(1728),
                                nn.Dropout(.25),nn.Linear(1728,48),nn.Tanh())
        self.side=nn.Linear(48,2)
        self.delta=nn.Sequential(nn.Linear(144,32),nn.Tanh(),nn.Dropout(.25),nn.Linear(32,1))

    def forward(self,x,pairs):
        h=self.proj(self.last(x))
        start,end=self.side(h).unbind(-1)
        left,right=pairs.T
        a,b=h[left],h[right]
        d=self.delta(torch.cat((a,b,(a-b).abs()),1)).flatten()
        return d+start[right]+end[left],start,end


def load(weight,folder=R):
    stem,last=backbone(weight)
    m=PagePair(last)
    m.load_state_dict(torch.load(folder/'pair.pt',map_location='cpu',weights_only=True))
    return stem,m.eval()


@torch.no_grad()
def predict(models,pdf):
    stem,m=models
    x=stem(pages(pdf))
    i=torch.arange(len(x)-1)
    p,s,e=(z.sigmoid() for z in m(x,torch.stack([i,i+1],1)))
    return [dict(prob=round(float(a),6),start=round(float(b),6),end=round(float(c),6))
            for a,b,c in zip(p,s[1:],e[:-1],strict=True)]
