import json,sys
from pathlib import Path
import torch
from torch.nn import functional as F
from torch.nn.utils.rnn import pad_sequence
from stage84.data import TRAIN,TUNE,CAL,DEV,examples
from stage110.audit import paths,R as base,SPECS,read
from stage115 import plan as first
from stage116 import plan as second
from stage117 import plan as third
from .sequence import Context,tensor


def batches():
    for _,r,t in examples(TRAIN+TUNE+CAL+DEV):
        yield tensor(r),torch.Tensor(t)
    sources=[(spec,paths(k,base/k)[0]) for k,spec in SPECS.items()]
    for spec,file in sources+[(m,m.R/'new/trace.jsonl') for m in (first,second,third)]:
        for (v,i,s,g),r in zip(spec.jobs(),read(file),strict=True):
            if (r['group'],r['packet'])!=(v,i):raise ValueError('unaligned')
            target=sum(([1]+[0]*(s['docs'][key]['pages']-1) for key in g),[])[1:]
            if len(r['z'])!=len(target):raise ValueError('target')
            yield tensor(r),torch.Tensor(target)


def fit(dest):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    xs,ys=zip(*batches())
    lengths=torch.tensor(list(map(len,ys)))
    x=pad_sequence(xs,batch_first=True)
    y=pad_sequence(ys,batch_first=True,padding_value=-1)
    states=[]
    logs=dict(edges=int(lengths.sum()),packets=len(xs),loss=[])
    for seed in (118,119,120):
        torch.manual_seed(seed)
        m=Context()
        opt=torch.optim.AdamW(m.parameters(),lr=.007,weight_decay=.05)
        log=[]
        for epoch in range(35):
            total=0
            for ids in torch.randperm(len(x)).split(48):
                k=lengths[ids]
                t=y[ids,:k.max()]
                valid=t>=0
                logits=m(x[ids],k)
                loss=F.binary_cross_entropy_with_logits(logits[valid],t[valid])
                opt.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(m.parameters(),3,error_if_nonfinite=True)
                opt.step()
                total+=loss.item()*int(k.sum())
            log.append(total/logs['edges'])
        states.append(m.state_dict())
        logs['loss'].append(dict(seed=seed,values=log))
    dest.mkdir(parents=True,exist_ok=True)
    torch.save(states,dest/'context.pt')
    (dest/'training.json').write_text(json.dumps(logs,indent=2)+'\n')


if __name__=='__main__':
    fit(Path(sys.argv[1]))
