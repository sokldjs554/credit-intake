"""One frozen error detector. Never alter a split or clear an existing review."""
from math import exp,isfinite
from pathlib import Path
import json
from stage78.policy import signal

def vector(r,i):
    e=r['new'][i]
    s=e['split']
    w=r['window'][i]
    a,b,t=[abs(s-p) for p in (w['single'],w['context'],r['heads'][i]['title'])]
    c=r['cues'][i]
    h=r['h'][i]
    return dict(split=s,context=b,single=a,both=min(a,b),title=t,uncertain=abs(a-b),
                prior=min(2,e['priority']),base=abs(s-e['start']),signed=h['signed'],
                number=signal(r,i),inner=c['inner'],continued=h['continued'],
                form=c['form_fields'],back=h['back'],short=c['short'],
                weak_link=(1-s)*int(not(h['continued'] or c['inner'] or h['back'])),
                consensus=(1-s)*(1-a)*(1-b),risk=r['heads'][i]['risk'],
                layout=abs(s-r['layout'][i]['split']),score=abs(s-r['scores'][i][0]))

def load():
    return json.loads((Path(__file__).resolve().parents[1]/'records/80b/rank.json').read_bytes())

def rescore(r,model):
    out=[]
    for i,e in enumerate(r['new']):
        x=vector(r,i)
        if list(x)!=model['keys'] or not all(map(isfinite,x.values())):
            raise ValueError('invalid model input')
        logit=model['bias']+sum(a*b for a,b in zip(x.values(),model['coef'],strict=True))
        if not isfinite(logit):
            raise ValueError('invalid risk')
        risk=1/(1+exp(-max(-40,min(logit,40))))
        a=dict(e,flags=e['flags'].copy())
        if x['both']>=.5 or risk>=.15:
            a.update(decision=None,review=True)
            a['flags'].append('heads_against_result' if x['both']>=.5 else 'predicted_error')
        if a['review']:
            a['priority']=round(a['priority']+2*risk+.45*int(x['both']>=.5),8)
        a['risk80b']=round(risk,8)
        out.append(a)
    return out
