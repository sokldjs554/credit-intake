"""Header prediction, risk ranking and reviewed proposals. All inputs are model-visible."""
from pathlib import Path
import json,math
from stage75.risk import predict

R=Path(__file__).resolve().parents[1]/'records/78'

def load():
    return json.loads((R/'model.json').read_bytes())

def title_vector(r,i):
    f,h,c=r['features'][i],r['h'][i],r['cues'][i]
    d={f'row_{j}':v for j,v in enumerate(r['ink'][i+1])}
    for x,keys,tag in [
        (h,'title heading back continued signed section legal prev_title same ref','h'),
        (c,'early title change repeated inner clause short terms form_fields annex continuation ragged plan reference','c'),
        (f,'back section form extra end v_mass v_center v_font v_gap v_width v_title_center v_prev_bottom v_header_delta','f')]:
        for k in keys.split():
            d[tag+k]=float(x[k])
    # Exclude explicit IDs, filename, issuer, source, index and baseline output.
    return d

def signal(r,i):
    c,h=r['cues'][i],r['h'][i]
    return bool(c['index'] or h['number'] or r['features'][i]['start'])

def risk_vector(r,i,b,title):
    f,h,c=r['features'][i],r['h'][i],r['cues'][i]
    s=b['split']
    p,q=r['scores'][i]
    flags=set(b['flags'])
    # No old priority here. It is an independently evaluated comparator.
    x=dict(split=s,number=signal(r,i),scan=bool(r['ocr']),
           disagreement=abs(s-title),ambiguous=min(title,1-title),
           title_against_model=abs(p-title),head=abs(s-p),inside=abs(1-s-q),
           signed_margin=math.tanh(r['z'][i]/4)*(1-2*s),margin=math.exp(-abs(r['z'][i])/4),
           refined=abs(b['start']-s),layout=abs(r['layout'][i]['split']-s),
           previous=abs(r['guard'][i]['split']-s),warnings=min(len(flags),6)/6,
           conflict=any('conflict' in a for a in flags),weak='weak_anchor' in flags,
           heading=c['title'],numberless=not signal(r,i) and not s,form=c['form_fields'],
           back=h['back'],continued=h['continued'],inner=c['inner'],section=h['section'],
           centered=f['v_title_center'],size=f['v_width'],gap=f['v_gap'])
    return x

def probabilities(r,model):
    result=[]
    for i,b in enumerate(r['prior77']):
        t=predict(model['title'],title_vector(r,i))
        risk=predict(model['rank'],risk_vector(r,i,b,t))
        if not all(math.isfinite(v) and 0<=v<=1 for v in (t,risk)):
            raise ValueError('invalid model output')
        result.append(dict(title=round(t,8),risk=round(risk,8)))
    return result

def protect(r,i):
    e=r['evidence'][i+1]
    return (signal(r,i) or e['number'] or r['regions'][i+1]['code'] or e['conflict']
            or e['back'] or e['reference'] or r['markers'][i+1]['back']
            or r['markers'][i+1]['subform'] or r['signals74'][i+1]['chapter']
            or r['topics'][i+1]['budget'] or r['context'][i+1]['trigger'])

def revise(r,params,*,rank=True,alerts=True,split=True):
    out=[]
    for i,(b,p) in enumerate(zip(r['prior77'],r['heads'],strict=True)):
        a=dict(b,flags=b['flags'].copy())
        t,risk=p['title'],p['risk']
        if rank:
            a['priority']=round(b['priority']+params['weight']*risk+
                params['dispute']*abs(t-b['split']),8)
        if not b['split'] and not protect(r,i) and t>=params['alert']:
            if alerts:
                a.update(review=True,decision=None)
                a['flags'].append('independent_title')
            if split and t>=params['split'] and (b['review'] or alerts):
                a.update(split=1,reason='independent_title',review=True,decision=None)
                if 'independent_title' not in a['flags']:
                    a['flags'].append('independent_title')
                if r['z'][i]<0 and 'primary_conflict' not in a['flags']:
                    a['flags'].append('primary_conflict')
        out.append(a)
    return out
