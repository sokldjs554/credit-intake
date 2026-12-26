"""Request a second look at the header only for conflicting image boundaries."""
import re
from stage81.policy import clean
from stage85.policy import inbox

def routes(r):
    if not r['ocr']:return {}
    plan={}
    for j,(b,p,c,k)in enumerate(zip(r['trial'],r['p84'],r['signs'][1:],r['cues'],strict=True),2):
        if not b['review'] or c['reverse'] or c['section'] or b['reason']!='keep':continue
        if b['split']:
            if c['clauses'] and (c['standard'] or k['terms']) and p<.6:
                plan[str(j)]='article'
        elif p>.8 or (p>.35 and (c['sparse'] or k['form_fields'])):
            plan[str(j)]='title'
    return plan

def cue(mode,line):
    s=clean(line)[:105]
    if mode=='article':
        return 'terms_article' if re.match('^제[0-9]+조목적이약관',s) else ''
    if re.search('작성요령|뒤쪽|뒷면|작성방법|구비서류|제출서류',s[:28]):return ''
    if re.search('필수.{0,27}정보.{0,6}동의[서세]',s[:66]):return 'consent_start'
    if '위임장' in s and ('위임' in s[:7] or '사용하는양식' in s or '수령' in s):
        return 'delegation'
    if re.match(r'^(?:[0-9]{4}년월일.{0,13})?(?:서약서|확약서|사업계획서|위임장)',s):
        return 'form_heading'
    return ''

def recover(r,obs):
    plan=routes(r)
    if set(plan)!=set(obs):raise ValueError('missing crop')
    out=[]
    for j,a in enumerate(r['trial'],2):
        b=dict(a,flags=a['flags'].copy())
        c=obs.get(str(j))
        if c:
            if c not in ('terms_article','delegation','consent_start','form_heading') or (c=='terms_article')!=(plan[str(j)]=='article'):
                raise ValueError('invalid cue')
            b.update(split=int(c!='terms_article'),review=True,decision=None,reason=c)
            b['flags'].append(c)
        out.append(b)
    return out
