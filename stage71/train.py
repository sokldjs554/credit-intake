"""Fit a small stacker on stages 69 and 70. Never read test data."""
import sys,json,torch
from pathlib import Path
from stage69.train import fit
from .dev import prepare,records,R
from .policy import vector,decide

def train(data,exclude):
    torch.manual_seed(710)
    return fit([(vector(r,i),t,w) for tag,r,y,w in data if tag!=exclude
                for i,t in enumerate(y)],True)

def metrics(data,tag,model):
    for v in ('original','reordered','jpeg','low','skew'):
        edges=[]
        for k,r,y,w in data:
            if tag!=k or r['group']!=v:
                continue
            edges.extend(zip(r['guard'],decide(r,model),r['z'],y,strict=True))
        for n in (0,1):
            order=sorted(edges,key=lambda e:(e[n]['review'],e[n]['priority'],-abs(e[2])),reverse=True)
            wrong=[j for j,e in enumerate(order) if e[n]['split']!=e[3]]
            yield dict(stage=tag,group=v,method=('guard','new')[n],n=len(edges),errors=len(wrong),
                       p20=sum(j>=len(edges)//5 for j in wrong),lost=sum(int(order[j][2]>=0)==order[j][3] for j in wrong),
                       silent=sum(not order[j][n]['review'] for j in wrong),review=sum(e[n]['review'] for e in edges))

if __name__=='__main__':
    torch.set_num_threads(1)
    if len(sys.argv)>1:
        prepare(Path(sys.argv[1]),R/'71/dev.jsonl')
    data=list(records())
    results=[m for tag in ['69','70'] for m in metrics(data,tag,train(data,tag))]
    for a,b in zip(results[::2],results[1::2]):
        print(a['stage'],a['group'],*(f"{k} {a[k]}>{b[k]}" for k in ('errors','p20','lost','silent','review')))
    for name,value in [('oof',results),('model',train(data,None))]:
        (R/f'71/{name}.json').write_text(json.dumps(value,indent=2)+'\n')
