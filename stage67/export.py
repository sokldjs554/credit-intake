"""Batch-one inference graph. Drop training-time padding and packed sequence ops."""
from pathlib import Path
import sys,json,hashlib
import torch
from torch import nn
import onnx
from onnxruntime.quantization import quantize_dynamic,QuantType
from stage65.train import Sequence,digest
from stage64.model import pair_text


def load(root,name='focus'):
    net=Sequence()
    net.load_state_dict(torch.load(root/(name+'.pt'),weights_only=True,map_location='cpu'))
    if digest(net)!=json.loads((root/'training.json').read_bytes())['models'][name]['digest']:
        raise ValueError('model mismatch')
    return net.eval()


class One(nn.Module):
    def __init__(self,net):
        super().__init__()
        self.net=net

    def forward(self,x,t):
        p=self.net.vision(x)
        a,c=p[:-1],p[1:]
        h=self.net.proj(torch.cat([t,a,c,(a-c).abs()],dim=1))
        z,_=self.net.gru(h.unsqueeze(0))
        return self.net.out(torch.cat([h,z.squeeze(0)],dim=1)).flatten()


def export(folder):
    torch.backends.mha.set_fastpath_enabled(False)
    model=One(load(folder)).eval()
    fp=folder/'focus.onnx'
    q=folder/'focus-int8.onnx'
    torch.onnx.export(model,(torch.zeros(4,1,80,64),torch.zeros(3,len(pair_text('',''))+16)),str(fp),
        input_names=['images','pairs'],output_names=['logits'],opset_version=17,dynamo=False,
        dynamic_axes={'images':{0:'pages'},'pairs':{0:'edges'},'logits':{0:'edges'}})
    quantize_dynamic(str(fp),str(q),weight_type=QuantType.QInt8,op_types_to_quantize=['MatMul','Gemm'])
    for p in (fp,q):
        m=onnx.load(str(p));onnx.checker.check_model(m)
        n=sum(node.op_type=='MatMulInteger' for node in m.graph.node)
        print(p.name,p.stat().st_size,n,hashlib.sha256(p.read_bytes()).hexdigest())
        if p==q and not n:
            raise ValueError('no INT8 operations')


if __name__=='__main__':
    export(Path(sys.argv[1]))
