"""Export stage119 to ORT Web, validate against original PyTorch."""
import sys,shutil
from pathlib import Path
import numpy as np
import onnxruntime as ort
import torch,torchvision
from stage119.model import load

class Pair(torch.nn.Module):
    def __init__(self,path):
        super().__init__()
        self.stem,self.head=load(path)
        self.register_buffer('mean',torch.tensor([.485,.456,.406])[:,None,None])
        self.register_buffer('std',torch.tensor([.229,.224,.225])[:,None,None])

    def forward(self,x):
        m=self.head
        feat=m.last(self.stem((x-self.mean)/self.std))
        # AdaptiveAvgPool2d((3,1)) on 8x6: bins [0,3), [2,6), [5,8)
        pooled=torch.stack([feat[:,:,a:b,:].mean((2,3)) for a,b in [(0,3),(2,6),(5,8)]],dim=-1)
        z=m.proj[1:](pooled.flatten(1))
        start,end=m.side(z).unbind(-1)
        a,b=z[:1],z[1:]
        return (m.delta(torch.cat((a,b,(a-b).abs()),1)).flatten()+start[1:]+end[:1]).sigmoid()

    def native(self,x):
        return self.head(self.stem((x-self.mean)/self.std),torch.tensor([[0,1]]))[0].sigmoid()

@torch.no_grad()
def export(backbone,assets,dist):
    dest=dist/'ai'
    dest.mkdir(exist_ok=True)
    model=Pair(backbone).eval()
    torch.manual_seed(130)
    x=torch.rand(2,1,256,192)
    path=dest/'pair.onnx'
    torch.onnx.export(model,x,path,opset_version=14,input_names=['pages'],output_names=['score'],dynamo=False)
    session=ort.InferenceSession(str(path),providers=['CPUExecutionProvider'])
    for im in (x,torch.zeros_like(x),torch.ones_like(x)):
        pred=session.run(None,{'pages':im.numpy()})[0]
        np.testing.assert_allclose(pred,model.native(im).numpy(),atol=1e-5)
    for name in ['ort.wasm.min.js','ort-wasm-simd.wasm.gz']:
        shutil.copyfile(assets/'vendor'/name,dest/name)
    for name in ['onnxruntime.txt','onnxruntime-third-party.txt']:
        shutil.copyfile(assets/'licenses'/name,dest/name)
    from importlib.metadata import distribution
    (dest/'torchvision.txt').write_text(distribution('torchvision').read_text('LICENSE'))
    print(path.stat().st_size)

if __name__=='__main__':export(*map(Path,sys.argv[1:]))
