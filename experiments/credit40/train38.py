"""Reproducible hard-case curriculum. Only synthetic images enter model training."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json
import cv2
import numpy as np
import torch
from PIL import Image,ImageDraw
from credit27.digits import AmountNet
from credit29.train import transform
from train37 import partition, font, FONTS, line

OUT=Path(__file__).parent
INIT='299d2134ec4ad5269145f2140baadbfc52999953696627c2360fc42da8a4ea96'
FACES=FONTS+['DejaVuSansMono-Bold.ttf','LiberationSerif-Bold.ttf','DejaVuSerif-Italic.ttf']
KINDS=('rule','occlusion','blur','fragment','compressed','tilt','faint','separated')
def make(y,face,kind,rng):
    u,ri=rng.uniform,rng.integers
    f=font(face,int(ri(17,41)))
    text=y
    if len(y)>3 and u()<.18 and y[0]!='0':text=format(int(y),',')
    l,t,r,b=f.getbbox(text)
    gap=int(ri(2,7)) if kind=='separated' else 0
    im=Image.new('L',(r-l+gap*(len(text)-1),b-t),245)
    draw=ImageDraw.Draw(im)
    color=int(ri(115,174) if kind=='faint' else ri(0,92))
    if gap:
        for i,ch in enumerate(text):draw.text((int(f.getlength(text[:i]))-l+i*gap,-t),ch,fill=color,font=f)
    else:draw.text((-l,-t),text,fill=color,font=f)
    h=im.height
    px=int(max(1,h*u(.08,.48)))
    py=int(h*u(.03,.42))
    a=np.pad(np.asarray(im),((py,py),(px,px)),constant_values=245)
    h,w=a.shape
    if kind=='rule':
        for _ in range(int(ri(1,3))):
            y0=int(ri(0,max(2,h//7)))
            if ri(2):y0=h-1-y0
            cv2.line(a,(0,y0),(w-1,y0+int(ri(-2,3))),int(ri(10,140)),int(ri(1,4)))
    if kind=='fragment':
        for _ in range(int(ri(1,4))):
            p=int(ri(0,max(1,px//2)))
            if ri(2):p=w-1-p
            cv2.line(a,(p,0),(p+int(ri(-1,2)),int(ri(h//3,h+1))),int(ri(0,145)),int(ri(1,3)))
    if kind=='occlusion':
        j=int(ri(px,w-px))
        a[:,j:j+max(1,int(im.height*u(.08,.20)))]=int(ri(160,250))
    if kind=='tilt':
        mat=cv2.getRotationMatrix2D((w/2,h/2),u(-6,6),1)
        mat[0,1]+=u(-.12,.12)
        a=cv2.warpAffine(a,mat,(w,h),borderValue=245)
    if kind=='blur':a=cv2.GaussianBlur(a,(7,7),u(.85,1.65))
    h2=int(ri(10,18)) if kind=='compressed' else h
    a=cv2.resize(a,(max(6,int(w*u(.69,1.25)*h2/h)),h2),interpolation=cv2.INTER_AREA)
    return np.clip(a+rng.normal(0,u(2,13),a.shape),0,255).astype(np.uint8)

def sample(rng):
    if rng.random()<.25:
        x,y=line(rng)
        return x,y,'replay'
    while True:
        n=int(rng.integers(2,5) if rng.random()<.45 else rng.integers(2,9))
        y=''.join(map(str,rng.integers(0,10,n)))
        if partition(y)<7:break
    kind=KINDS[int(rng.integers(len(KINDS)))]
    a=make(y,FACES[int(rng.integers(len(FACES)))],kind,rng)
    return transform(a,'original'),y,kind

def train():
    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    seed=38151
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    src=OUT/'print37.pt'
    if sha256(src.read_bytes()).hexdigest()!=INIT:raise ValueError('source checkpoint')
    net=AmountNet()
    net.load_state_dict(torch.load(src,map_location='cpu',weights_only=True))
    net.train().to(memory_format=torch.channels_last)
    steps=500
    batch=32
    opt=torch.optim.AdamW(net.parameters(),lr=.00025)
    sch=torch.optim.lr_scheduler.OneCycleLR(opt,.00045,steps,pct_start=.12)
    lossfn=torch.nn.CTCLoss(blank=0)
    distinct=set()
    hist=[]
    counts=Counter()
    for step in range(steps):
        images,ys,kinds=zip(*(sample(rng) for _ in range(batch)))
        counts.update(kinds)
        distinct.update(ys)
        z=net(torch.from_numpy(np.stack(images))[:,None])
        loss=lossfn(z.log_softmax(-1).transpose(0,1),torch.tensor([int(ch)+1 for y in ys for ch in y]),
                    torch.full((batch,),z.size(1)),torch.tensor(list(map(len,ys))))
        if not torch.isfinite(loss):raise ValueError('loss not finite')
        opt.zero_grad(set_to_none=True)
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(net.parameters(),3.,error_if_nonfinite=True)
        opt.step()
        sch.step()
        if not step or (step+1)%50==0:
            hist.append(dict(step=step+1,loss=loss.item(),gradient_norm=norm.item()))
            print(hist[-1],flush=True)
    dst=OUT/'hard38.pt'
    torch.save(net.eval().state_dict(),dst)
    log=dict(seed=seed,steps=steps,batch=batch,kinds=counts,distinct=len(distinct),
             source=INIT,sha=sha256(dst.read_bytes()).hexdigest(),torch=str(torch.__version__),
             fonts={k:sha256(Path(font(k,22).path).read_bytes()).hexdigest() for k in FACES},
             last_batch_samples=hist)
    (OUT/'train38.json').write_text(json.dumps(log,indent=2))
if __name__=='__main__':train()
