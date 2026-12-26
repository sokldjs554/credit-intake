"""Score a possible boundary error, not the presence of a boundary."""
import json,math
from pathlib import Path
import torch
from torch import nn
from stage84.data import TRAIN,TUNE,CAL,DEV,examples,R
from stage84.train import stats

def vector(r,i):
    b=r.get('safe',r['new'])[i]
    s=b['split']
    if s not in (0,1):raise ValueError('proposal')
    p=r['window'][i]
    z=1/(1+math.exp(-max(-50,min(50,r['z'][i]))))
    values=[z,p['single'],p['context'],p['restored'],r['heads'][i]['title'],b['start']]
    if not all(0<=q<=1 for q in values) or not math.isfinite(r['z'][i]):raise ValueError('score')
    diffs=[abs(s-q) for q in values]
    flags=b['flags']
    return [s,int(bool(r['ocr'])),float(b['review']),len(flags)/10,
            min(3,b['priority']),min(diffs),max(diffs),sum(diffs)/6,
            *diffs,*[int(k in flags) for k in ('override','small_margin','after_signature',
             'possible_start','weak_anchor','heading_conflict','shared_banner')]]

def net(d):
    return nn.Sequential(nn.Linear(d,12),nn.Tanh(),nn.Linear(12,1))

def data(tags):
    rows=[];y=[]
    for _,r,truth in examples(tags):
        for i,t in enumerate(truth):
            rows.append(vector(r,i))
            y.append(float(t!=r.get('safe',r['new'])[i]['split']))
    return torch.tensor(rows,dtype=torch.float32),torch.tensor(y)[:,None]

def train():
    torch.set_num_threads(1)
    torch.manual_seed(95)
    list(examples(TRAIN+TUNE+CAL+DEV)) # validates institution separation
    x,y=data(TRAIN)
    a,b=data(TUNE)
    c,d=data(CAL)
    m=net(x.shape[1])
    opt=torch.optim.AdamW(m.parameters(),lr=.018,weight_decay=.04)
    loss=nn.BCEWithLogitsLoss()
    best=float('inf')
    curve=[]
    for epoch in range(1,151):
        opt.zero_grad()
        v=loss(m(x),y)
        v.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(),5,error_if_nonfinite=True)
        opt.step()
        valid=loss(m(a),b).item()
        curve.append([epoch,v.item(),valid])
        if valid<best:
            weights={k:t.tolist() for k,t in m.state_dict().items()}
            best=valid
            chosen=epoch
    m.load_state_dict({k:torch.tensor(t) for k,t in weights.items()})
    logits=m(c).detach()
    T=min([i/100 for i in range(50,251)],key=lambda t:loss(logits/t,d).item())
    log=dict(epoch=chosen,temperature=T,curve=curve)
    for name,(xx,yy) in zip(['train','selection','calibration','development'],[(x,y),(a,b),(c,d),data(DEV)]):
        z=m(xx).detach()
        log[name]=dict(errors=int(yy.sum()),before=stats(z.sigmoid(),yy),after=stats((z/T).sigmoid(),yy))
    (R/'90/train.json').write_text(json.dumps(log,indent=2))
    (R/'90/risk.json').write_text(json.dumps(dict(weights=weights,d=x.shape[1],temperature=T)))
    print({k:v for k,v in log.items() if k!='curve'})

def load():
    cfg=json.loads((R/'90/risk.json').read_bytes())
    m=net(cfg['d'])
    m.load_state_dict({k:torch.tensor(t) for k,t in cfg['weights'].items()})
    return m.eval(),cfg['temperature']

@torch.inference_mode()
def probabilities(r,model):
    if not r['z']:return []
    m,t=model
    x=torch.tensor([vector(r,i) for i in range(len(r['z']))],dtype=torch.float32)
    if not torch.isfinite(x).all():raise ValueError('features')
    return (m(x)/t).sigmoid().flatten().tolist()

if __name__=='__main__':train()
