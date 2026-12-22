"""Fine tune a private copy of the stage 37 network in RAM, on development pages only."""
from copy import deepcopy
from hashlib import sha256
from time import perf_counter
import numpy as np
import torch
from credit29.train import transform
from stage36 import c

SEED=39041
EPOCHS=4

def digest(net):
    h=sha256()
    for k,v in sorted(net.state_dict().items()):
        h.update(k.encode())
        h.update(v.detach().cpu().numpy().tobytes())
    return h.hexdigest()

class Digits(torch.utils.data.Dataset):
    def __init__(self,rows):
        self.rows=rows
    def __len__(self):return len(self.rows)
    def __getitem__(self,i):
        x,y=self.rows[i]
        return torch.from_numpy(x),torch.tensor([int(d)+1 for d in y],dtype=torch.long)

def pack(rows):
    xs,ys=zip(*rows)
    return torch.stack(xs)[:,None],torch.cat(ys),torch.tensor([len(y) for y in ys])

def train(base,rows):
    c.require(len(rows)>=16,'학습 가능한 숫자 칸이 16개 미만입니다.')
    torch.manual_seed(SEED)
    t=perf_counter()
    before=digest(base.net)
    reader=deepcopy(base)
    net=reader.net
    loader=torch.utils.data.DataLoader(Digits(rows),batch_size=32,shuffle=True,
        num_workers=0,collate_fn=pack,generator=torch.Generator().manual_seed(SEED))
    opt=torch.optim.AdamW([dict(params=net.conv.parameters(),lr=0.000055),
                           dict(params=net.rnn.parameters(),lr=0.00016),
                           dict(params=net.head.parameters(),lr=0.00016)],weight_decay=.01)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(opt,T_max=len(loader)*EPOCHS,eta_min=1e-5)
    lossfn=torch.nn.CTCLoss(blank=0)
    hist=[]
    net.train()
    # Preserve the source batch statistics for this small target-domain sample.
    for layer in net.modules():
        if isinstance(layer,torch.nn.BatchNorm2d):layer.eval()
    for epoch in range(EPOCHS):
        total=0.
        maxnorm=0.
        for x,y,lengths in loader:
            opt.zero_grad(set_to_none=True)
            logits=net(x)
            loss=lossfn(logits.log_softmax(-1).transpose(0,1),y,
                        torch.full_like(lengths,logits.shape[1]),lengths)
            c.require(bool(torch.isfinite(loss)),'학습 손실 비정상')
            loss.backward()
            norm=torch.nn.utils.clip_grad_norm_(net.parameters(),3.,error_if_nonfinite=True)
            maxnorm=max(maxnorm,float(norm))
            opt.step()
            schedule.step()
            total+=float(loss.detach())*len(x)
        hist.append(dict(epoch=epoch+1,mean_ctc=total/len(rows),max_grad=maxnorm))
        print('개발 페이지 추가 학습',epoch+1,'/',EPOCHS,'CTC',round(total/len(rows),5),flush=True)
    net.eval()
    after=digest(net)
    c.require(digest(base.net)==before and after!=before,'기준 모델 변경 또는 추가 학습 실패')
    reader.read(np.zeros((32,80),np.uint8))
    return reader,dict(n=len(rows),seed=SEED,epochs=hist,steps=len(loader)*EPOCHS,
                       source=before,trained=after,seconds=perf_counter()-t)
