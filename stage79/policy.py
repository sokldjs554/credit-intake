"""Packet-local context model, independent review and proposal protection."""
import json,math
from pathlib import Path
from stage75.risk import predict
from stage78.policy import protect,signal,title_vector

R=Path(__file__).resolve().parents[1]/'records/79'

def load():
    return json.loads((R/'model.json').read_bytes())

def vector(r,i,aligned=True,neighbors=True):
    visual=r['visual']
    x=title_vector(r,i)
    def desc(j):
        page=visual[j]
        return page['geom' if aligned else 'raw'],page['ink'] if aligned else r['ink'][j]
    geom,ink=desc(i+1)
    x.update({'row_'+str(k):a for k,a in enumerate(ink)})
    x.update({'type_'+str(k):a for k,a in enumerate(geom)})
    if neighbors:
        for offset in (-2,-1,1,2):
            j=i+1+offset
            valid=0<=j<len(visual)
            g,h=desc(j) if valid else ([0.]*9,[0.]*20)
            feats=[valid,*g[:7],h[1],h[4],h[6],h[9],
                abs(g[0]-geom[0]),abs(g[1]-geom[1]),abs(g[4]-geom[4]),abs(g[5]-geom[5])]
            x.update({f'n{offset}_{k}':a for k,a in enumerate(feats)})
    return x

def scores(r,model):
    result=[]
    for i in range(len(r['z'])):
        x=vector(r,i)
        vals=dict(context=predict(model['window'],x),
                  raw=predict(model['window'],vector(r,i,False)),
                  single_raw=predict(model['single'],vector(r,i,False,False)),
                  single=predict(model['single'],vector(r,i,True,False)),
                  restored=predict(model['title'],{k:x[k] for k in model['title']['keys']}))
        if any(not math.isfinite(p) for p in vals.values()):
            raise ValueError('nonfinite prediction')
        result.append({k:round(a,8) for k,a in vals.items()})
    return result

def strong(geom):
    top,height,left,right,offset,size,gap,_,_=geom
    return (height>.12 and size>.65 and geom[7]<=.35) or (min(left,right)>.1 and offset<.12 and size>=.5 and height>.07 and gap>=.25)

def revise(r,params,*,rank=True,alerts=True,split=True,view='context'):
    out=[]
    for i,(b,sc) in enumerate(zip(r['prior78'],r['window'],strict=True)):
        a=dict(b,flags=b['flags'].copy())
        g=r['visual'][i+1]['raw' if view=='raw' else 'geom']
        title=strong(g)
        if view=='raw':
            p=.5*(sc['raw']+sc['single_raw'])
        elif view=='context':
            p=.5*(sc['single']+sc['context'])
        else:
            p=sc[view]
        conflict=abs(b['split']-p)
        if rank:
            a['priority']=round(a['priority']+params['weight']*conflict+
                params['bold']*int(title and not b['split']),8)
        if alerts and not b['split'] and (title or p>=params['alert']):
            a.update(review=True,decision=None)
            a['flags'].append('visual_heading' if title else 'context_start')
        if alerts and b['split'] and p<1-params['alert'] and not signal(r,i):
            a.update(review=True,decision=None)
            a['flags'].append('context_inside')
        # Compare across the packet only. Repeated text or a continuation
        # must not trigger a split based solely on headline geometry.
        series=title and g[5]>.65 and any(
            strong(r['visual'][j]['raw' if view=='raw' else 'geom'])
            for j in (i,i+2) if j<len(r['visual']))
        if r['cues'][i]['repeated'] or r['h'][i]['continued']:
            series=False
        if (split and a['review'] and not b['split'] and not protect(r,i)
                and (p>=params['split'] or series)):
            a.update(split=1,reason='heading_series' if series else 'window_start',decision=None)
            a['flags'].append('window_start')
            if r['z'][i]<0 and 'primary_conflict' not in a['flags']:
                a['flags'].append('primary_conflict')
        out.append(a)
    return out
