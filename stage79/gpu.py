"""Kaggle experiment. Torch only, no network or private data."""
import time,json,statistics,sys,math
from pathlib import Path
import torch
from torch import nn

def sync(device):
    if device=='cuda':
        torch.cuda.synchronize()

def tensor(x,device):
    return torch.tensor(x,dtype=torch.float64,device=device)

def fit_head(train,dev,width,seed,device):
    torch.manual_seed(seed)
    def tensors(rows):
        return (tensor([x[:width] for x,_,_ in rows],device),
                tensor([y for _,y,_ in rows],device),tensor([w for _,_,w in rows],device))
    x,y,w=tensors(train)
    v,z,u=tensors(dev)
    mean=x.mean(0)
    sd=x.std(0).clamp_min(.035)
    x,v=[((t-mean)/sd).clamp(-4,4) for t in (x,v)]
    net=nn.Sequential(nn.Linear(width,16),nn.Tanh(),nn.Linear(16,1)).double().to(device)
    opt=torch.optim.AdamW(net.parameters(),lr=.014,weight_decay=.045)
    best=math.inf
    sync(device)
    start=time.perf_counter()
    for epoch in range(1,71):
        opt.zero_grad()
        loss=nn.functional.binary_cross_entropy_with_logits(net(x).flatten(),y,weight=w)
        loss.backward()
        nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if epoch%5==0:
            with torch.no_grad():
                bce=nn.functional.binary_cross_entropy_with_logits(net(v).flatten(),z,weight=u).item()
                if bce<best:
                    best=bce
                    state={k:a.clone() for k,a in net.state_dict().items()}
                    selected=epoch
    sync(device)
    seconds=time.perf_counter()-start
    net.load_state_dict(state)
    return net.eval(),mean,sd,dict(best_epoch=selected,dev_loss=best,train_seconds=seconds)

@torch.inference_mode()
def measure(net,x,device):
    # Inputs already on device. One synchronized forward at a time.
    def forward():
        return net(x).flatten().sigmoid()
    for _ in range(25):
        forward()
    sync(device)
    values=[]
    for _ in range(100):
        start=time.perf_counter_ns()
        forward()
        sync(device)
        values.append((time.perf_counter_ns()-start)/1e6)
    return dict(batch=len(x),p50_ms=statistics.median(values),p95_ms=sorted(values)[94])

def run(data,device):
    if device=='cuda':
        if not torch.cuda.is_available():
            raise RuntimeError('Kaggle Settings에서 GPU T4를 선택하고 Run All을 다시 실행하세요.')
        torch.cuda.reset_peak_memory_stats()
    if device not in ('cpu','cuda'):
        raise ValueError(device)
    torch.set_num_threads(1)
    out=dict(stage=79,device=device,python=sys.version.split()[0],torch=str(torch.__version__),
             cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(0) if device=='cuda' else None,
             train=len(data['train']),dev=len(data['dev']),scope='boundary heads only, cached features',
             precision='float64',warmup=25,repetitions=100)
    for col,(name,width,seed) in enumerate(zip(('single','context'),data['widths'],(179,79))):
        print(name,'학습 중',flush=True)
        net,mean,sd,head=fit_head(data['train'],data['dev'],width,seed,device)
        rows=data['test']
        x=tensor([r[0][:width] for r in rows],device)
        x=((x-mean)/sd).clamp(-4,4)
        with torch.inference_mode():
            pred=net(x).flatten().sigmoid().tolist()
        if not all(map(math.isfinite,pred)):
            raise ValueError('nonfinite output')
        head['max_abs_diff']=max(abs(a-b[2+col]) for a,b in zip(pred,rows))
        head['decision_diff']=sum((a>=.5)!=(b[2+col]>=.5) for a,b in zip(pred,rows))
        head['match']=head['max_abs_diff']<1e-5 and head['decision_diff']==0
        head['timing']=[measure(net,x[:n],device) for n in (1,71)]
        head['test']={}
        for name_v in ('original','reordered','jpeg','low','skew'):
            pairs=[(a>=.5,b[1]) for a,b in zip(pred,rows) if b[-1]==name_v]
            assert len(pairs)==71
            head['test'][name_v]=dict(correct=sum(a==y for a,y in pairs),n=len(pairs))
        out[name]=head
        print(name,head,flush=True)
    out['peak_allocated_mib']=torch.cuda.max_memory_allocated()/2**20 if device=='cuda' else None
    out['both_match']=out['single']['match'] and out['context']['match']
    return out
