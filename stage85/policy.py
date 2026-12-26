"""Independent evidence, reviewed corrections, and a bounded first-pass inbox."""
import math,re
from stage81.policy import clean
from stage83.reset import revise
from stage79.queue import schedule

FORM=re.compile('신청서|계획서|확인서|확인증|동의서|위임장|서약서|업체현황|증명서|청구서|확약서|약정서')
def signals(text):
    t=clean(text[:220])
    s=t[:52]
    return dict(
        standard=bool(re.search('약관|규정집',s[:28])),
        clauses=bool(re.search('제[0-9]{1,3}조|목차|부칙',s)),
        serial=bool(re.match('(?:별지|서식|양식|붙임|별첨)(?:서식)?제?[0-9]',s)),
        form=bool(FORM.search(s)),
        reverse=bool(re.search('뒷면|뒤쪽|이면|작성요령|작성방법',s[:9])),
        section=bool(re.search('^[0-9]{1,2}(?:개인|정보|제공|수집|활용|조회|동의|제삼자)',s)),
        signed=bool(re.search('서명|날인|귀하|귀중',clean(text[-200:]))),
        sparse=len(t)<14)

def process(r,psi,marks):
    pages=r['evidence82']['pages']
    if len(marks)!=len(r['new'])+1 or len(pages)!=len(marks):raise ValueError('page count')
    chain=False
    out=revise(r)
    for i,(b,p) in enumerate(zip(out,psi,strict=True)):
        if not 0<=p<=1:raise ValueError('invalid prediction')
        a,c=marks[i:i+2]
        chain=chain or a['standard']
        code=c['serial'] and pages[i+1]['code']!=pages[i]['code']
        if code or c['form'] and not c['section'] and not c['reverse']:
            chain=False
        action=None
        if c['reverse'] and not code:
            action=(0,'reverse_side')
        elif chain and not c['serial'] and (c['clauses'] or not c['form'] and p<.5):
            action=(0,'contract_body')
        elif c['section'] and not c['serial'] and not c['form'] and not a['signed']:
            action=(0,'numbered_clause')
        elif code and not c['reverse'] and (c['form'] or a['serial'] or a['signed']):
            action=(1,'new_number')
        elif c['form'] and not c['section'] and not c['reverse'] and a['signed'] and p>.55:
            action=(1,'signed_then_form')
        if action and action[0]!=b['split'] and b['reason']!='form_restart':
            b.update(split=action[0],review=True,decision=None,reason=action[1])
            b['flags'].append(action[1])
        conflict=1-p if b['split'] else p
        if conflict>=.65 or c['sparse'] or (c['serial'] and not b['split'] and not c['reverse']):
            b.update(review=True,decision=None)
            b['flags'].append('sparse_or_conflict')
        # Ranking is a score, not a calibrated error probability.
        high=b['reason']=='form_restart' or 'restart_conflict' in b['flags']
        b['priority']=round(3*high+1.5*conflict+min(2,max(0,b['priority']))*.22+
            .55*(c['sparse'] or c['serial'] and not b['split'])+.3*(c['form']!=bool(b['split'])),7)
    return out

def inbox(batch):
    if not batch or len({r['group'] for r in batch})!=1:raise ValueError('one condition')
    n=sum(len(r['new']) for r in batch)
    cap=n//5
    for r in batch:
        for a,b in zip(r['new'],r['trial'],strict=True):
            if (a['review'] or a['split']!=b['split']) and not b['review']:
                raise ValueError('unsafe release')
    items=schedule([dict(r,new=r['trial'])for r in batch],cap)
    return dict(capacity=cap,review_now=items[:cap],waiting=items[cap:],automatic_registration=False)
