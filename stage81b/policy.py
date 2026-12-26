"""A numbered form differs from an internal section. Only store category signals."""
import re,unicodedata
from stage81.policy import clean

NUMBER=re.compile(r'(별지|서식|붙임|별첨)(?:서식)?제?(\d{1,3})(?!\d)')
FORM=re.compile('신청서|동의서|원서|증명서|약정서|희망원|심사표|계획서|서약서|소개서|이력서|확인서|협약서|승인서|명단|평가서|추천서')
def page(text):
    lead=unicodedata.normalize('NFKC',text[:120])
    s=clean(lead)
    label=NUMBER.search(s[:57])
    serial=''
    if label and not re.search('목차|목록|제출서류|작성요령|구비서류|작성방법',s[:label.start()+8]):
        # Require a plausible form heading after the label. Do not store free text.
        if FORM.search(s[label.end():label.end()+34]):
            serial=label[1]+str(int(label[2]))
    match=re.search(r'체크리스트\s*[\[(【（]\s*([가-힣]{2,15})\s*[]）)】]',lead[:40])
    section=bool(re.match(r'^[^가-힣]{0,9}세부(?:사업|연구|운영|활동)계획서',lead))
    return dict(serial=serial,section=section,qualifier=match[1] if match else '')

def extract(texts):
    # Packet-local indices separate subtypes without saving the contents in parentheses.
    classes={}
    out=[]
    for text in texts:
        x=page(text)
        v=x.pop('qualifier')
        x['subtype']=classes.setdefault(v,len(classes)+1) if v else 0
        out.append(x)
    return out

def revise(r,*,listed=True):
    pages=r['structure81']
    titles=r['title81'] if listed else r['first_title']
    if len(pages)!=len(titles):
        raise ValueError('unaligned signals')
    names={e['title'] for e in r['list81']} if listed else set()
    results=[]
    for i,(a,rel,z) in enumerate(zip(r['stage81'] if listed else r['bare'],r['relation'],r['z'],strict=True)):
        left,right=pages[i:i+2]
        x,y=left['serial'],right['serial']
        e=dict(a,flags=a['flags'].copy())
        reason=''
        if right['section'] and not y and titles[i].endswith('계획서') and titles[i] in names:
            if e['split']:
                reason='listed_plan_section'
                e['split']=0
        elif not e['split'] and rel not in ('ordered','first'):
            if x and y and x!=y and x[:2]==y[:2]:
                reason='distinct_serial'
            elif left['subtype'] and right['subtype'] and left['subtype']!=right['subtype']:
                reason='distinct_checklist'
            elif y and not x:
                if titles[i+1] and titles[i+1]!=titles[i] and not right['section']:
                    reason='new_form_code'
                else:
                    e['flags'].append('unresolved_serial')
                    e.update(review=True,decision=None)
            if reason:
                e['split']=1
        if reason:
            e.update(review=True,decision=None,reason=reason,priority=round(e['priority']+1,8))
            e['flags'].append(reason)
            if e['split']!=int(z>=0) and 'primary_conflict' not in e['flags']:
                e['flags'].append('primary_conflict')
        results.append(e)
    return results
