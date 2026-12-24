"""Error ranking only. No packet identifier, issuer, ground truth or condition."""
import math
from pathlib import Path
import json

R=Path(__file__).resolve().parents[1]/'records/75'
def vector(r,i,b):
    s=b['split']
    p,q=r['scores'][i]
    f=r['features'][i]
    z=r['z'][i]
    c=r['cues'][i]
    h=r['h'][i]
    # Orient confidence relative to the actual decision. A high value means disagreement.
    x=dict(split=s,scan=bool(r['ocr']),margin=(1-2*s)*math.tanh(z/4),
           uncertain=math.exp(-abs(z)/3),start=abs(s-b['start']),
           head=abs(s-p),inside=abs(1-s-q),gap=abs(p+q-1),
           policy=abs(s-r['guard'][i]['split']),flags=min(len(b['flags']),6)/6,
           geom=abs(s-r['layout'][i]['split']),priority=min(2,b['priority'])/2)
    for k in ('number','title','section','back','continued','signed','empty'):
        x['h_'+k]=h[k]
    for k in ('index','number','short','continuation','plan','form_fields','reference','inner'):
        x['c_'+k]=c[k]
    for k in ('form','start','end','label','v_header_delta','v_gap','v_center','v_mass','v_prev_mass','v_rules','v_width'):
        x[k]=f[k]
    if not all(math.isfinite(v) for v in x.values()):
        raise ValueError('invalid feature')
    return x

def load():
    return json.loads((R/'model.json').read_bytes())

def predict(model,x):
    if list(x)!=model['keys']:
        raise ValueError('wrong feature schema')
    v=[min(4,max(-4,(a-b)/c)) for a,b,c in zip(x.values(),model['mean'],model['std'],strict=True)]
    for j,layer in enumerate(model['layers']):
        v=[sum(a*b for a,b in zip(w,v,strict=True))+bias for w,bias in zip(*layer,strict=True)]
        if j==0:
            v=[math.tanh(a) for a in v]
    return 1/(1+math.exp(-v[0]))
