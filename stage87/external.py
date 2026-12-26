"""Repeat pair-level inference with deployment-like batches. Record downstream effects."""
import json,sys,subprocess
from pathlib import Path
import numpy as np,torch
from stage84.train import stats,load
from stage84.data import examples,R,features
from stage85.policy import process
from stage86b.policy import routes
from .bench import session

@torch.inference_mode()
def check():
    torch.set_num_threads(1)
    m=load()
    engines={k:session(R/'87'/k) for k in ('boundary.onnx','boundary-int8.onnx')}
    results={}
    for tag in ('86','86b','86c'):
        probabilities={k:[] for k in ['torch','raw',*engines]}
        targets=[]
        counts={k:dict(flips=0,route_changes=0,proposal_changes=0) for k in engines}
        for _,r,y in examples((tag,)):
            x=torch.tensor([list(features(r,i).values()) for i in range(len(y))])
            z=m(x)
            p=z.sigmoid().flatten()
            torch.testing.assert_close(p,torch.tensor(r['p84']))
            probabilities['torch'].extend(p.tolist())
            probabilities['raw'].extend((z*.95).sigmoid().flatten().tolist())
            targets.extend(y)
            for k,call in engines.items():
                q=torch.from_numpy(call(x.numpy())).sigmoid().flatten()
                trial=process(r,q.tolist(),r['signs'])
                counts[k]['flips']+=int(((q>=.5)!=(p>=.5)).sum())
                counts[k]['route_changes']+=int(routes(r)!=routes(dict(r,trial=trial)))
                counts[k]['proposal_changes']+=sum(a['split']!=b['split'] for a,b in zip(trial,r['trial'],strict=True))
                probabilities[k].extend(q.tolist())
        results[tag]=dict(evaluation={k:stats(torch.tensor(p),torch.tensor(targets))for k,p in probabilities.items()},delta=counts)
    return results

if __name__=='__main__':print(json.dumps(check(),indent=2))
