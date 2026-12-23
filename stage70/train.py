"""Train separate native/scan sequence specialists with an auxiliary inside-application loss."""
from pathlib import Path
import json,sys
import torch
from torch import nn
from torch.nn.utils.rnn import pad_sequence,pack_padded_sequence,pad_packed_sequence
from audit60 import rows

R=Path(__file__).resolve().parents[1]/'records/70'
KEYS='number same back continued title signed repeat heading close front plan preview ref strict_number empty section legal prev_title'.split()

def vector(row,visual):
    if len(visual)!=len(row['z'])+1:
        raise ValueError('unaligned pages')
    edges=[]
    for i,(z,h,k) in enumerate(zip(row['z'],row['h'],row['k'],strict=True)):
        left,right=visual[i:i+2]
        features=[max(-7.,min(7.,z)),*[float(h[key]) for key in KEYS],
                  *[float(k[key]) for key in ['heading','number','back','close']],
                  *left,*right,*[abs(a-b) for a,b in zip(left,right,strict=True)]]
        edges.append(features)
    x=torch.tensor(edges,dtype=torch.float32)
    if not torch.isfinite(x).all():
        raise ValueError('nonfinite')
    return x

class Boundary(nn.Module):
    def __init__(self,width):
        super().__init__()
        self.project=nn.Sequential(nn.Linear(width,24),nn.Tanh(),nn.Dropout(.22))
        self.gru=nn.GRU(24,12,bidirectional=True,batch_first=True)
        self.head=nn.Linear(48,2)

    def forward(self,x,lengths):
        h=self.project(x)
        seq=pack_padded_sequence(h,lengths,batch_first=True,enforce_sorted=False)
        enc,_=self.gru(seq)
        ctx,_=pad_packed_sequence(enc,batch_first=True)
        return self.head(torch.cat([h,ctx],dim=-1))

def targets(docs):
    y=[]
    for d in docs:
        y.append([1.,0.])
        y.extend([[0.,float(d['kind']=='application')]]*(d['pages']-1))
    return torch.tensor(y[1:])

def examples(cache):
    for stage,src in [('67','new'),('68','output'),('68b','output')]:
        plan=json.loads((R.parent/stage/'plan.json').read_bytes())
        for r in rows(R.parent/stage/(src+'.jsonl')):
            i,v=r['packet'],r['group']
            if v=='repeat' or not r['z']:
                continue
            docs=[plan['docs'][k] for k in plan['packets'][i-1]]
            visual=cache[stage,i,'original' if v=='reordered' else v]
            if v=='reordered':
                n=docs[0]['pages']
                docs=docs[1:]+docs[:1]
                visual=visual[n:]+visual[:n]
            x=vector(r,visual)
            y=targets(docs)
            if len(y)!=len(x):
                raise ValueError('label alignment')
            yield ('scan' if v in ('jpeg','low','skew') else 'native'),x,y

def fit(items,aux):
    torch.manual_seed(700)
    X,Y=zip(*items)
    lens=torch.tensor([len(x) for x in X])
    flat=torch.cat(X)
    mean=flat.mean(0)
    std=flat.std(0).clamp_min(.03)
    x=pad_sequence([((a-mean)/std).clamp(-4,4) for a in X],batch_first=True)
    y=pad_sequence(Y,batch_first=True)
    mask=(torch.arange(x.shape[1])[None,:]<lens[:,None]).float()
    model=Boundary(flat.shape[1])
    optim=torch.optim.AdamW(model.parameters(),lr=.009,weight_decay=.04)
    trace=[]
    for step in range(65):
        optim.zero_grad()
        logits=model(x,lens)
        loss=nn.functional.binary_cross_entropy_with_logits(logits,y,reduction='none')
        objective=(mask*(loss[:,:,0]+aux*loss[:,:,1]*(1+3*y[:,:,1]))).sum()/mask.sum()
        objective.backward()
        nn.utils.clip_grad_norm_(model.parameters(),2.)
        optim.step()
        trace.append(round(objective.item(),7))
    return dict(mean=mean,std=std,state=model.state_dict()),dict(
        lengths=len(items),edges=int(mask.sum()),starts=int(y[:,:,0].sum()),
        inside_application=int(y[:,:,1].sum()),loss=trace)

def train(visual,out):
    torch.set_num_threads(1)
    cache={(s,i,v):x for s,i,v,x in rows(visual) if s!='69'}
    data=list(examples(cache))
    log={}
    for stream in ['scan','native']:
        for aux in [0.,.5]:
            name=stream if aux else stream+'_plain'
            weights,log[name]=fit([(x,y) for tag,x,y in data if tag==stream],aux)
            with (out/(name+'.pt')).open('xb') as f:
                torch.save(weights,f)
            print(name,log[name]['edges'],log[name]['inside_application'],log[name]['loss'][-1],flush=True)
    (out/'train.json').write_text(json.dumps(log,indent=2)+'\n')

def load(path):
    cfg=torch.load(path,map_location='cpu',weights_only=True)
    model=Boundary(len(cfg['mean']))
    model.load_state_dict(cfg['state'])
    return model.eval(),cfg['mean'],cfg['std']

@torch.inference_mode()
def predict(model,r,visual):
    x=vector(r,visual)
    if not len(x):
        return []
    net,mean,std=model
    return net(((x-mean)/std).clamp(-4,4)[None],torch.tensor([len(x)]))[0].sigmoid().tolist()

if __name__=='__main__':
    train(*map(Path,sys.argv[1:]))
