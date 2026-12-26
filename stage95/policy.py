"""Preserve the legacy block. Evaluate a smaller proposed review list separately."""
from math import isfinite
from .risk import probabilities
from stage86c.policy import queue

def annotate(r,model):
    ps=probabilities(r,model)
    rows=[]
    for i,(e,p,q) in enumerate(zip(r['safe'],ps,r['p84'],strict=True)):
        if not 0<=p<=1 or not 0<=q<=1 or e['split'] not in (0,1):raise ValueError('predictions')
        s=e['split']
        h=r['h'][i]
        marks=r['signs'][i+1]
        # Corroborated transitions vs. conflicting visual, lexical and order cues.
        cont=h['back'] or h['continued'] or marks['reverse']
        start=h['strict_number'] or marks['serial']
        conflict=bool((s and cont) or (not s and start and not cont))
        disagreement=abs(q-s)
        score=.56*p+.28*disagreement+.16*min(1,max(0,e['priority'])/2)
        if conflict:score+=.4
        if e['reason'] in ('attachment','folio','form_restart','form_heading','delegation','consent_start'):
            score+=.28
        if (s and start and not cont) or (not s and cont and not start):score*=.45
        proposal=action(r,i)
        if proposal!=s:score+=.55
        # Only suppress a warning with explicit corroboration and low estimated risk.
        supported=(s and start and not cont) or (not s and cont and not start)
        weak=(p<.05 and disagreement<.2 and not conflict and e['reason']=='keep')
        review=bool(e['review'] and not (weak and supported))
        rows.append(dict(right=i+2,split=proposal,baseline=s,retain=review,flag=bool(e['review']),score=score,risk=p,p84=q,
                         reason=e['reason'],conflict=conflict))
    return rows

def rank(batch,model):
    before=queue(batch)
    prior=before['review_now']+before['waiting']
    original={(x['packet'],x['right']):x['rank'] for x in prior}
    rows=[]
    for r in batch:
        for x in annotate(r,model):
            key=r['packet'],x['right']
            old=original.get(key)
            if bool(old)!=x['flag']:raise ValueError('flag mismatch')
            rows.append(dict(x,packet=key[0],original=old))
    cap=before['capacity']
    # No information about other conditions or the labels enters the queue.
    order=sorted(rows,key=lambda x:(-x['score'],x['packet'],x['right']))
    for i,x in enumerate(order,1):
        x.update(rank=i,shortlist=i<=cap,
                 # A second list keeps pending legacy checks and adds risky omissions.
                 blocked=x['retain'] or i<=cap or x['conflict'] or x['risk']>=.5,
                 automatic_registration=False)
    return rows

def action(r,i):
    b,h,w=r['safe'][i],r['h'][i],r['window'][i]
    if (r['ocr'] and b['review'] and b['split'] and b['reason']=='keep'
        and 'context_inside' in b['flags'] and 'weak_anchor' in b['flags']
        and not any(h[k] for k in ('number','heading','title','front','legal','signed'))
        and r['signs'][i+1]['sparse'] and not r['title81'][i+1]
        and max(w['context'],w['single'],w['restored'])<.10 and r['p84'][i]<.4):
        return 0
    return b['split']
