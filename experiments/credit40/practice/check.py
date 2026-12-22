import torch
from copy import deepcopy
from vit40 import StripViT,make_optimizer
from . import my_vit

def verify():
    torch.set_num_threads(1)
    torch.manual_seed(40)
    net=StripViT().eval()
    for n in (1,3):
        x=torch.rand(n,1,32,160)
        z=my_vit.forward(net,x)
        if z.shape!=(n,40,11):raise ValueError('forward shape')
        torch.testing.assert_close(z,net(x))
    a,b=net.train(),deepcopy(net)
    op,ref=make_optimizer(a),make_optimizer(b)
    ctc=torch.nn.CTCLoss(blank=0)
    for i in range(2):
        x=torch.rand(2,1,32,160)
        y=torch.tensor([1,1,5,3,10])
        lengths=torch.tensor([2,3])
        torch.manual_seed(401+i)
        loss=my_vit.step(a,x,y,lengths,op,ctc)
        torch.manual_seed(401+i)
        ref.zero_grad(set_to_none=True)
        target=ctc(b(x).log_softmax(-1).transpose(0,1),y,torch.full_like(lengths,40),lengths)
        target.backward()
        torch.nn.utils.clip_grad_norm_(b.parameters(),3.,error_if_nonfinite=True)
        ref.step()
        torch.testing.assert_close(loss,target)
        for m,n in zip(a.parameters(),b.parameters(),strict=True):
            torch.testing.assert_close(m,n)
            torch.testing.assert_close(m.grad,n.grad)
    print('ViT 순전파 배치 1·3 및 CTC 학습 2회 검증 통과',flush=True)
    return my_vit.step
