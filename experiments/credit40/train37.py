"""CPU transfer on generated printed digit lines only. No external document input."""
import json, hashlib
from pathlib import Path
from functools import lru_cache
import torch
import cv2
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from credit27.digits import AmountNet
from credit29.train import transform

OUT=Path(__file__).resolve().parent
FONTS=['DejaVuSans.ttf','DejaVuSerif.ttf','DejaVuSansMono.ttf','DejaVuSans-Bold.ttf',
       'DejaVuSansCondensed.ttf','LiberationSans-Regular.ttf','LiberationMono-Regular.ttf',
       'LiberationSerif-Regular.ttf','LiberationSans-Bold.ttf']
SEED=37191
def partition(y):
    return int(hashlib.sha256(('print37/'+y).encode()).hexdigest(),16)%10

@lru_cache(None)
def font(name,sz):
    return ImageFont.truetype(name,sz)

def line(rng):
    ri=rng.integers
    u=rng.uniform
    while True:
        y=''.join(map(str,ri(0,10,int(ri(2,9)))))
        if partition(y)<7:break
    text=y
    if len(y)>=4 and u()<.2 and y[0]!='0':text=f'{int(y):,}'
    f=font(FONTS[ri(len(FONTS))],int(ri(15,39)))
    l,t,r,b=f.getbbox(text)
    h,w=b-t,r-l
    base=Image.new('L',(w,h),245)
    ImageDraw.Draw(base).text((-l,-t),text,font=f,fill=int(ri(0,100)))
    pad=int(u(0,.32)*h) if u()<.85 else int(u(.32,.65)*h)
    x=np.pad(np.asarray(base),((pad,pad),(int(h*u(0,.35)),int(h*u(0,.35)))),constant_values=245)
    x=cv2.resize(x,(max(6,int(x.shape[1]*u(.74,1.26))),x.shape[0]),interpolation=cv2.INTER_LINEAR)
    h,w=x.shape
    if u()<.21:
        edge=int(ri(0,2))
        cv2.line(x,(0,edge*(h-1)),(w-1,edge*(h-1)),int(ri(0,125)),int(ri(1,4)))
    if u()<.12:
        j=int(ri(0,w))
        x[:,j:j+max(1,h//10)]=230
    if u()<.28:
        mat=cv2.getRotationMatrix2D((w/2,h/2),u(-3,3),1)
        x=cv2.warpAffine(x,mat,(w,h),borderValue=245)
    if u()<.28:x=cv2.GaussianBlur(x,(5,5),u(.4,1.3))
    x=np.clip(x+rng.normal(0,u(0,12),x.shape),0,255).astype(np.uint8)
    return transform(x,'original'),y

def train():
    torch.manual_seed(SEED)
    torch.set_num_threads(3)
    cv2.setNumThreads(1)
    rng=np.random.default_rng(SEED)
    net=AmountNet()
    src=Path('records/27/noise.pt')
    sh=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    assert sh(src)=='02d207d89b6512fd243f01fa58192734aa6209e120d8b0e97db70e236c65d0d6'
    net.load_state_dict(torch.load(src,map_location='cpu',weights_only=True))
    net.train().to(memory_format=torch.channels_last)
    steps=480
    batch=32
    opt=torch.optim.AdamW(net.parameters(),lr=.0004)
    sched=torch.optim.lr_scheduler.OneCycleLR(opt,.00065,steps,pct_start=.1)
    lossfn=torch.nn.CTCLoss(blank=0)
    history=[]
    distinct=set()
    for i in range(steps):
        x,y=zip(*(line(rng) for _ in range(batch)))
        distinct.update(y)
        z=net(torch.from_numpy(np.stack(x))[:,None])
        target=torch.tensor([int(k)+1 for s in y for k in s])
        loss=lossfn(z.log_softmax(-1).transpose(0,1),target,
                    torch.full((batch,),z.shape[1]),torch.tensor(list(map(len,y))))
        if not torch.isfinite(loss):raise ValueError('nonfinite loss')
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),3.,error_if_nonfinite=True)
        opt.step()
        sched.step()
        if i==0 or (i+1)%40==0:
            history.append([i+1,round(loss.item(),6)])
            print(history[-1],flush=True)
    ckpt=OUT/'print37.pt'
    torch.save(net.eval().state_dict(),ckpt)
    log=dict(seed=SEED,tensor_version=str(torch.__version__),weights_sha=sh(ckpt),source_sha=sh(src),steps=steps,
             batch=batch,synthetic_samples=steps*batch,unique_texts=len(distinct),last_batch_losses=history,
             font_hashes={n:sh(Path(font(n,21).path)) for n in FONTS})
    (OUT/'train37.json').write_text(json.dumps(log,indent=2))
if __name__=='__main__':train()
