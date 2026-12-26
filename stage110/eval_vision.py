"""Compare raw, prior, constant and paired votes at the same original boundaries."""
import json
from .bias import calibration,decision,vector,R,measure,read,index,reference,score,vote


def report():
    fit=calibration()
    if fit!=json.loads((R/'bias.json').read_bytes()):
        raise ValueError('calibration changed')
    labels=reference(R/'external/boundaries.csv')
    keys={(p,r) for p in {i for i,_ in labels} for r in (2,max(j for i,j in labels if i==p))}
    scored=read(R/'external-vlm.jsonl')
    f,b=[index([x for x in scored if x['mode']==mode]) for mode in ('forward','reverse')]
    if not (len(scored)==12 and set(f)==set(b)==keys):
        raise ValueError('wrong pairs')
    threshold=json.loads((R.parent/'105/vlm.json').read_bytes())['threshold']
    trials={}
    pairs=[]
    for k in sorted(keys):
        v=vector(f[k],b[k])
        votes=dict(raw={'Yes':'START','No':'CONTINUE'}.get(f[k]['raw'],'UNKNOWN'),
                   prior=vote(score(f[k]),threshold),
                   paired=decision(fit['model'],v),
                   all_start='START',all_continue='CONTINUE')
        pairs.append(dict(packet=k[0],right=k[1],truth=labels[k],scores=v,**votes))
        for method,y in votes.items():
            trials.setdefault(method,{})[k]=y
    return dict(methods={m:measure(y,labels) for m,y in trials.items()},pairs=pairs)

if __name__=='__main__':
    print(json.dumps(report(),indent=2))
