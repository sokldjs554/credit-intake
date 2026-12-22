"""No labels or page keys in a prediction. No synthesized digits."""
from dataclasses import dataclass
from math import log
import numpy as np
import policy38 as a
import policy37 as p

LIMIT=.90
MODES=('pair','tuned','selective')

@dataclass(frozen=True)
class Read:
    text:str
    q:float
    calls:int
    extra:bool=False

def score(x):
    return float(np.clip(x,0.,1.)) if np.isfinite(x) else 0.

def base_read(nets,x,w):
    raw={k:p.exact(nets[k],x,True) for k in ('print','old')}
    text,q,_=a.pick({'pair':w},raw,'pair')
    return Read(text,q,sum(v.calls for v in raw.values())),raw

def route(b):
    return not b.text or b.q<LIMIT

def inputs(b,raw,t):
    # Only the frozen pair's decision and the new OCR value compete.
    for v in dict.fromkeys((b.text,t.text)):
        if not p.valid(v):continue
        yield v,[1.,float(v==b.text),b.q,b.q*(v==b.text),len(v)/8.,
                 float(v==t.text),score(t.score),score(t.score)*(v==t.text),
                 t.views.count(v)/len(t.views),float(len(v)<=3),
                 *[float(raw[k].text==v) for k in ('print','old')],
                 *[score(raw[k].score)*float(raw[k].text==v) for k in ('print','old')]]

def combine(b,raw,t,w):
    if not np.any(w):return Read(b.text,b.q,b.calls+t.calls,True)
    offered={v:a.probability(w,x) for v,x in inputs(b,raw,t)}
    text=max(offered,key=offered.get) if offered else ''
    return Read(text,offered.get(text,0.),b.calls+t.calls,True)

def read(mode,nets,x,model):
    if mode=='tuned':
        t=p.exact(nets['tuned'],x,True)
        return Read(t.text,score(t.score),t.calls)
    if mode not in ('pair','selective'):raise ValueError('mode')
    b,raw=base_read(nets,x,model['pair'])
    if mode=='pair' or not route(b):return b
    return combine(b,raw,p.exact(nets['tuned'],x,True),model['resolver'])

def logit(q):
    q=min(1-1e-6,max(q,1e-6))
    return log(q/(1-q))

def fit_scale(rows):
    # Nondecreasing Platt map. Invalid proposals are never accepted.
    valid=[(r.q,y) for r,y in rows if r.text]
    if len(valid)<30 or len(set(y for q,y in valid))<2:return None
    w=a.fit([([1.,logit(q)],y) for q,y in valid],2,1.)
    return w.tolist() if w[1]>0 else None

def calibrated(scale,r):
    if not r.text:return -1.
    return a.probability(scale,[1.,logit(r.q)]) if scale is not None else r.q

def calibrate(rows,gate):
    scale=fit_scale(rows)
    vals=[(calibrated(scale,r),good) for r,good in gate]
    cut=a.threshold(vals) if len(vals)>=100 and len(rows)>=30 else None
    passed=[good for v,good in vals if cut is not None and v>cut]
    return dict(scale=scale,threshold=cut,cal_n=len(rows),gate_n=len(gate),
                gate_correct=sum(passed),gate_wrong=len(passed)-sum(passed),
                gate_hold=len(gate)-len(passed),feasible=cut is not None)

def collect(nets,model,rows):
    out={k:[] for k in ('pair','selective')}
    for x,y in rows:
        b,raw=base_read(nets,x,model['pair'])
        z=combine(b,raw,p.exact(nets['tuned'],x,True),model['resolver']) if route(b) else b
        out['pair'].append((b,b.text==y))
        out['selective'].append((z,z.text==y))
    return out
