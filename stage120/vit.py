"""DeiT-Tiny, 12 layers, 3 attention heads. Load only verified official weights."""
from hashlib import sha256
from pathlib import Path
import torch
from torch import nn
from torch.nn import functional as F
from stage119.model import pages

R=Path(__file__).resolve().parents[1]/'records/120'
SHA='a1311bcf4f24e3c95adaa75535db67bc4412d95535b98f7c1dfd1164dda41c97'


class Attention(nn.Module):
    def __init__(self):
        super().__init__()
        self.qkv=nn.Linear(192,576)
        self.proj=nn.Linear(192,192)

    def forward(self,x,cls_only):
        n,t,_=x.shape
        q,k,v=self.qkv(x).view(n,t,3,3,64).permute(2,0,3,1,4)
        z=F.scaled_dot_product_attention(q[:,:,:1] if cls_only else q,k,v)
        return self.proj(z.transpose(1,2).reshape(n,-1,192))


class Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.attn=Attention()
        self.norm1=nn.LayerNorm(192,eps=1e-6)
        self.norm2=nn.LayerNorm(192,eps=1e-6)
        self.mlp=nn.Sequential()
        self.mlp.add_module('fc1',nn.Linear(192,768))
        self.mlp.add_module('gelu',nn.GELU())
        self.mlp.add_module('fc2',nn.Linear(768,192))

    def forward(self,x,cls_only=False):
        h=(x[:,:1] if cls_only else x)+self.attn(self.norm1(x),cls_only)
        return h+self.mlp(self.norm2(h))


class Stem(nn.Module):
    def __init__(self):
        super().__init__()
        self.patch_embed=nn.Module()
        self.patch_embed.proj=nn.Conv2d(3,192,16,16)
        self.cls_token=nn.Parameter(torch.zeros(1,1,192))
        self.pos_embed=nn.Parameter(torch.zeros(1,197,192))
        self.blocks=nn.Sequential(*(Block() for _ in range(11)))

    def forward(self,x):
        x=F.interpolate(x,size=(224,224),mode='bicubic',align_corners=False)
        t=self.patch_embed.proj(x).flatten(2).transpose(1,2)
        return self.blocks(torch.cat((self.cls_token.expand(len(x),-1,-1),t),1)+self.pos_embed)


class Pair(nn.Module):
    def __init__(self):
        super().__init__()
        self.last=Block()
        self.norm=nn.LayerNorm(192,eps=1e-6)
        self.side=nn.Linear(192,2)
        self.link=nn.Sequential(nn.Dropout(.25),nn.Linear(576,64),nn.GELU(),nn.Linear(64,1))

    def forward(self,x,pairs):
        h=self.norm(self.last(x,True)[:,0])
        s,e=self.side(h).unbind(1)
        a,b=pairs.T
        z=self.link(torch.cat([h[a],h[b],(h[a]-h[b]).abs()],1)).flatten()
        return z+s[b]+e[a],s,e


def load(path,tuned=None):
    if not path.exists():
        torch.hub.download_url_to_file('https://dl.fbaipublicfiles.com/deit/deit_tiny_patch16_224-a1311bcf.pth',
                                       str(path),hash_prefix=SHA)
    if sha256(path.read_bytes()).hexdigest()!=SHA:raise ValueError('checkpoint changed')
    state=torch.load(path,map_location='cpu',weights_only=True)['model']
    stem=Stem().eval().requires_grad_(False)
    stem.load_state_dict({k:state[k] for k in stem.state_dict()})
    m=Pair()
    m.last.load_state_dict({k:state['blocks.11.'+k] for k in m.last.state_dict()})
    m.norm.load_state_dict({k:state['norm.'+k] for k in m.norm.state_dict()})
    if tuned:
        m.load_state_dict(torch.load(tuned,map_location='cpu',weights_only=True))
    return stem,m.eval()


@torch.no_grad()
def predict(models,pdf):
    stem,m=models
    h=stem(pages(pdf))
    i=torch.arange(len(h)-1)
    z,s,e=m(h,torch.stack((i,i+1),1))
    return [[round(float(k),6) for k in a] for a in zip(z.sigmoid(),s.sigmoid()[1:],e.sigmoid()[:-1],strict=True)]
