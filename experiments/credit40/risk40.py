"""Select a confidence model on disjoint development folds. Never inspect test labels."""
from math import log
import numpy as np
from policy37 import exact,priority,valid
from policy38 import probability,fit,calibration,threshold
from metrics37 import triage

def features(p):
    if not valid(p.text):return None
    q=float(np.clip(p.score,1e-6,1-1e-6))
    return [1.,log(q/(1-q)),q,p.support/p.calls,len(p.text)/8.,
            float(p.support<2),float(p.calls==3),float(len(p.text)==2),
            float(len(set(p.views))==1),float(all(len(v)==len(p.text) for v in p.views))]

def confidence(rule,p):
    x=features(p)
    if x is None:return -1.
    if rule['chosen']=='raw':return priority(p)
    return probability(rule['weights'],x if rule['chosen']=='multi' else x[:2])

def build(net,cal,gate):
    ans=[]
    for x,y in cal:
        pred=exact(net,x,True)
        feat=features(pred)
        if feat is not None:ans.append((feat,pred.text==y))
    candidates=[dict(chosen='raw',weights=[])]
    if len(ans)>=30 and len({y for _,y in ans})==2:
        simple=fit([(x[:2],y) for x,y in ans],2,2.)
        if simple[1]>0:candidates.append(dict(chosen='platt',weights=simple.tolist()))
        candidates.append(dict(chosen='multi',weights=fit(ans,10,4.).tolist()))
    preds=[(exact(net,x,True),y) for x,y in gate]
    stats={}
    if not preds:return dict(**candidates[0],cut=None,gate=stats,feasible=False)
    for rule in candidates:
        rows=[(confidence(rule,p),p.text==y) for p,y in preds]
        calstat=calibration([q for q,y in rows],['correct' if y else 'wrong' for q,y in rows])
        stats[rule['chosen']]={k:calstat[k] for k in ('brier','ece')}
    # Raw wins ties. A replacement must be no worse on both gate metrics.
    eligible=[r for r in candidates if all(stats[r['chosen']][k]<=stats['raw'][k] for k in ('brier','ece'))]
    best=min(eligible,key=lambda r:stats[r['chosen']]['brier'])
    vals=[(confidence(best,p),p.text==y) for p,y in preds]
    cut=threshold(vals) if len(vals)>=100 else None
    passed=[good for q,good in vals if cut is not None and q>cut]
    return dict(**best,cut=cut,gate=stats,feasible=cut is not None,
                gate_pass=len(passed),gate_wrong=len(passed)-sum(passed),n=len(preds))

def evaluate(rule,preds,states):
    raw=[priority(p) for p in preds]
    scores=[confidence(rule,p) for p in preds]
    return dict(before=calibration(raw,states),after=calibration(scores,states),
                uncalibrated_review=triage(raw,states,None)['27.5pct'],
                review=triage(scores,states,rule['cut']))
