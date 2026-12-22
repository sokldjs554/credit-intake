"""Synthetic-only pretraining. Same 480 seeded batches used for print37. Distillation disclosed."""
from pathlib import Path
import hashlib,json,torch,cv2
from torch.nn import functional as F
import numpy as np
from train37 import line,SEED,AmountNet
from vit40 import StripViT
D=Path(__file__).parent
def main():
    torch.set_num_threads(3)
    cv2.setNumThreads(1)
    torch.manual_seed(4001)
    rng=np.random.default_rng(SEED)
    src=D/'print37.pt'
    teacher=AmountNet()
    teacher.load_state_dict(torch.load(src,map_location='cpu',weights_only=True))
    teacher.eval()
    net=StripViT()
    cache=[]
    ys=set()
    h=hashlib.sha256()
    for i in range(480):
        x,y=zip(*(line(rng) for _ in range(32)))
        ys.update(y)
        image=torch.from_numpy(np.stack(x))[:,None]
        h.update(image.numpy().tobytes())
        h.update('|'.join(y).encode())
        with torch.no_grad():soft=(teacher(image)/2.).softmax(-1)
        cache.append((image,soft,torch.tensor([int(d)+1 for v in y for d in v]),torch.tensor(list(map(len,y)))))
        if (i+1)%120==0:print('prepared',i+1,flush=True)
    assert len(ys)==11293
    opt=torch.optim.AdamW(net.parameters(),lr=.001)
    sch=torch.optim.lr_scheduler.OneCycleLR(opt,.0013,epochs=5,steps_per_epoch=len(cache),pct_start=.08)
    hist=[]
    for ep in range(5):
        losses=[]
        for i in rng.permutation(len(cache)):
            x,soft,target,lengths=cache[i]
            opt.zero_grad(set_to_none=True)
            z=net(x)
            ctc=F.ctc_loss(z.log_softmax(-1).transpose(0,1),target,torch.full_like(lengths,40),lengths)
            kd=F.kl_div((z/2.).log_softmax(-1),soft,reduction='none').sum(-1).mean()*4
            loss=ctc+kd
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),2.,error_if_nonfinite=True)
            opt.step()
            sch.step()
            losses.append([float(ctc.detach()),float(kd.detach())])
        hist.append(np.mean(losses,axis=0).tolist())
        print(ep+1,hist[-1],flush=True)
    path=D/'strip.pt'
    torch.save(net.eval().state_dict(),path)
    report=dict(steps=2400,examples=15360,strings=len(ys),epochs=5,ctc_kd=hist,
        input_sha=h.hexdigest(),teacher=hashlib.sha256(src.read_bytes()).hexdigest(),
        sha=hashlib.sha256(path.read_bytes()).hexdigest(),parameters=sum(p.numel() for p in net.parameters()))
    (D/'pretrain40.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
