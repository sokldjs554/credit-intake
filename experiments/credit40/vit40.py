"""Strip ViT for OCR. 40 overlapping patches, no class token. CPU only."""
import torch
from torch import nn

class StripViT(nn.Module):
    def __init__(self,width=96):
        super().__init__()
        self.patch=nn.Conv2d(1,width,(32,12),stride=(32,4),padding=(0,4))
        self.pos=nn.Parameter(torch.randn(1,40,width)*.02)
        self.local=nn.Conv1d(width,width,5,padding=2,groups=width)
        self.blocks=nn.ModuleList([nn.TransformerEncoderLayer(width,4,2*width,dropout=.03,
                              activation="gelu",batch_first=True,norm_first=True) for _ in range(3)])
        self.norm=nn.LayerNorm(width)
        self.head=nn.Linear(width,11)
    def forward(self,x):
        t=self.patch(x).squeeze(2)
        t=(t+self.local(t)).transpose(1,2)+self.pos
        for layer in self.blocks:t=layer(t)
        return self.head(self.norm(t))

def make_optimizer(net):
    return torch.optim.AdamW([
        dict(params=net.patch.parameters(),lr=.000055),
        dict(params=[p for name,p in net.named_parameters() if not name.startswith('patch.')],lr=.00016)
    ],weight_decay=.01)
