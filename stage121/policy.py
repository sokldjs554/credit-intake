from math import isfinite
from struct import pack,unpack
from functools import lru_cache
import json
from .plan import R


@lru_cache(maxsize=1)
def weights():
    return json.loads((R/'forest.json').read_bytes())


def predict(x,model=None):
    m=model if model is not None else weights()
    if len(x)!=m['inputs'] or not all(map(isfinite,x)):raise ValueError('bad features')
    # sklearn trees convert input to float32 before thresholding.
    x=unpack(f'{len(x)}f',pack(f'{len(x)}f',*x))
    total=0
    for tree in m['trees']:
        j=0
        while tree[j][0]!=-1:
            l,r,k,z,_=tree[j]
            j=l if x[k]<=z else r
        total+=tree[j][4]
    return round(total/len(m['trees']),7)


def assess(rows,cut,release,alarm):
    result=[]
    for r in rows:
        p=r['p121']
        if not 0<=p<=1 or r['automatic_registration'] is not False:raise ValueError('unsafe input')
        old=r['proposal']
        risk=abs(p-old)
        # Inside announcements a new section often looks like a new form.
        # Opening a missed form requires a second visual vote.
        suspect_start=bool(r['in_notice'] and old)
        change=risk>=cut and (suspect_start or (not old and r['vit']==1))
        proposal=1-old if change else old
        protected=bool(r['protected'] or r['mandatory'] or r['conflict'] or r['old']!=r['split'] or
                       r['veto'] or r['disagree'] or change)
        retain=r['alert'] and (risk>=release or r['vit']!=old)
        alert=bool(protected or suspect_start or risk>=alarm or retain)
        result.append(dict(**r,decision121=proposal,alert121=alert,changed121=change,
            locked121=protected,removed121=bool(r['alert'] and not alert),
            added121=bool(not r['alert'] and alert),rank121=0))
    queue=sorted((z for z in result if z['alert121']),
                 key=lambda z:(-abs(z['p121']-z['decision121']),not z['urgent'],z['right']))
    for j,r in enumerate(queue,1):r['rank121']=j
    for r in result:r.update(urgent121=0<r['rank121']<=len(result)//5,waiting121=r['rank121']>len(result)//5)
    return result
