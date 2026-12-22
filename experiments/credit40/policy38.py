"""CPU-only inference. No label or document ID is accepted by the selector."""
import copy,hashlib,json
from pathlib import Path
from math import log
from time import perf_counter
import numpy as np
import torch
from credit29.reader import frozen
import policy37 as p
import specialist
from stage36 import c,NOISE
from metrics37 import summary,triage

DIR=Path(__file__).parent
ORDER=('print','hard','old')
MODES=('vote','print_stop','hard_stop','pair','fusion')

def networks():
    base=frozen(Path('run/models'),Path('run/logs'),['noise'])[1]['noise']
    c.require(base.info['sha256']==NOISE,'기준 모델 확인 필요')
    printed=specialist.load(base)
    h=copy.deepcopy(printed)
    meta=json.loads((DIR/'train38.json').read_text())
    path=DIR/'hard38.pt'
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    c.require(sha==meta['sha'] and meta['source']==printed.info['sha256'],'38 모델 확인 필요')
    h.net.load_state_dict(torch.load(path,weights_only=True,map_location='cpu'))
    h.net.eval()
    h.info['sha256']=sha
    h.read(np.zeros((40,100),np.uint8))
    return dict(print=printed,hard=h,old=base)

def probability(w,x):
    z=np.dot(w,x)
    return float(1/(1+np.exp(-np.clip(z,-30,30))))

def fit(examples,dim,penalty=2.0):
    # L2 regularization including a small prior for the intercept keeps one-class folds finite.
    w=np.zeros(dim)
    if not examples:return w
    X=np.asarray([x for x,y in examples],dtype=np.float64)
    y=np.asarray([y for x,y in examples],dtype=np.float64)
    reg=np.eye(dim)*penalty
    reg[0,0]=.25
    for _ in range(25):
        u=1/(1+np.exp(-np.clip(X@w,-30,30)))
        d=np.linalg.solve((X.T*(u*(1-u)))@X+reg,X.T@(u-y)+reg@w)
        w-=d
        if np.linalg.norm(d)<1e-7:break
    c.require(bool(np.isfinite(w).all()),'점수 보정 오류')
    return w

def pool(raw,mode):
    # The fusion route does not consult old if both specialists already agree.
    if mode=='pair':return {k:raw[k] for k in ('print','old')}
    if mode!='fusion':raise ValueError('mode')
    keys=('print','hard') if p.valid(raw['print'].text) and raw['print'].text==raw['hard'].text else ORDER
    return {k:raw[k] for k in keys}

def features(raw):
    valid=list(dict.fromkeys(v.text for v in raw.values() if p.valid(v.text)))
    out={}
    for text in valid:
        x=[1.,len(text)/8.,float(len(text)<=3),float(len(valid)==1)]
        for key in ORDER:
            v=raw.get(key)
            if v is None:
                x.extend([0.]*8)
                continue
            same=float(v.text==text)
            score=float(v.score) if np.isfinite(v.score) else 0.
            strength=max(0.,min(1.,score))
            x.extend([1.,same,same*strength,same*log(max(strength,1e-8))/8,
                      v.views.count(text)/max(1,len(v.views)),float(len(text)<len(v.text)),
                      float(len(text)>len(v.text)),(1-same)*strength])
        out[text]=x
    return out

def pick(models,raw,mode):
    used=pool(raw,mode)
    table=features(used)
    if not table:return '',0.,None
    scores={k:probability(models[mode],x) for k,x in table.items()}
    # Deterministic insertion order with print as tie break. Never splice digits.
    text=max(scores,key=scores.get)
    best=scores[text]
    runner=max((s for k,s in scores.items() if k!=text),default=0.)
    xx=table[text]+[best,best-runner]
    return text,best,xx

def predict(model,raw):
    text,q,xx=pick(model,raw,'fusion')
    return text,q,(probability(model['risk'],xx) if xx is not None else -1.)

def threshold(rows):
    # Strict >. On infeasibility no automatic pass is permitted.
    n=len(rows)
    best=None
    for t in sorted({0.}|{s for s,y in rows if 0<s<1}):
        passed=[y for s,y in rows if s>t]
        wrong=len(passed)-sum(passed)
        if passed and wrong*100<=len(passed) and (n-len(passed))*200<=55*n:
            best=t
            break
    return best

def learn(folds):
    # Aggregated examples, never individual data, may leave memory.
    training,cal,gate=folds
    model={}
    for mode in ('pair','fusion'):
        samples=[]
        for raw,y in training:
            for text,x in features(pool(raw,mode)).items():samples.append((x,text==y))
        model[mode]=fit(samples,28)
    rows=[]
    for raw,y in cal:
        text,_,x=pick(model,raw,'fusion')
        if x is not None:rows.append((x,text==y))
    model['risk']=fit(rows,30,4.)
    vals=[]
    for raw,y in gate:
        t,_,q=predict(model,raw)
        vals.append((q,t==y))
    cut=threshold(vals) if training and rows and len(vals)>=100 else None
    passed=[good for q,good in vals if cut is not None and q>cut]
    meta=dict(fold_cells=list(map(len,folds)),threshold=cut,feasible=cut is not None,
              gate_correct=sum(passed),gate_wrong=len(passed)-sum(passed),gate_hold=len(vals)-len(passed),
              limits=dict(error_bps=100,capacity_per_200=55))
    return model,meta

def calibration(scores,states):
    q=np.maximum(0.,np.asarray(scores))
    target=np.asarray([a=='correct' for a in states],dtype=float)
    bins=np.minimum(9,(10*q).astype(int))
    ece=0.
    stats=[]
    for i in range(10):
        sel=bins==i
        if not sel.any():continue
        a,b=float(q[sel].mean()),float(target[sel].mean())
        ece+=float(sel.mean())*abs(a-b)
        stats.append(dict(bin=i,n=int(sel.sum()),score=a,observed=b))
    return dict(brier=float(np.mean((q-target)**2)),ece=ece,bins=stats)

def read_all(nets,gray):
    raw={}
    times={}
    for k in ORDER:
        t=perf_counter()
        raw[k]=p.exact(nets[k],gray,True)
        times[k]=(perf_counter()-t)*1000
    return raw,times

def standalone(nets,gray,model):
    # Measured end to end from an in-memory crop, independent of cached diagnostic reads.
    raw={k:p.exact(nets[k],gray,True) for k in ('print','hard')}
    if not p.valid(raw['print'].text) or raw['print'].text!=raw['hard'].text:
        raw['old']=p.exact(nets['old'],gray,True)
    text,q,safe=predict(model,raw)
    return text,q,safe,sum(v.calls for v in raw.values())
