"""Keep an auditable proposal. Evidence never clears a review flag."""
from .risk import vector,predict
import re

def serial(code):
    return re.sub('[^0-9-]','',code)

def score(r,model):
    return [round(predict(model,vector(r,j,b)),8) for j,b in enumerate(r['old'])]

def apply(r,*,labels=True,rank=True):
    out=[]
    seen=set()
    for i,(q,roi) in enumerate(zip(r['evidence'],r['regions'],strict=True)):
        new=roi['code'] if labels else ''
        if i:
            b=r['old'][i-1]
            s=b['split']
            flags=b['flags'].copy()
            why='keep'
            risk=r['risk'][i-1]
            priority=risk if rank else b['priority']
            if rank and risk>=.25 and not b['review']:
                flags.append('risk_alert')
            if new:
                number=serial(new)
                back=q['back'] or r['markers'][i]['back']
                inconsistent=(q['conflict'] or (q['number'] and str(q['number'])!=number)
                              or (r['signals74'][i]['required'] and new.startswith('필수')
                                  and [number]!=list(map(str,r['signals74'][i]['required']))))
                if inconsistent or back:
                    flags.append('serial_conflict')
                    priority+=1
                elif not s:
                    flags.append('new_serial')
                    if new not in seen and not q['reference'] and not r['signals74'][i]['chapter']:
                        s,why=1,'isolated_serial'
                    else:
                        priority+=.6
                        why='unresolved_serial'
            if s!=int(r['z'][i-1]>=0) and 'primary_conflict' not in flags:
                flags.append('primary_conflict')
            out.append(dict(split=s,review=bool(flags),decision=None if flags else s,
                            flags=flags,reason=why,priority=round(priority,8),start=b['start']))
        if new:
            seen.add(new)
    return out
