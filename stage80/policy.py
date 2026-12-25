"""Match an ordered list of headings, with no issuer, page ID or target labels."""
import re

PART = re.compile(r'자기소개|(?:학업|수학|연구|직무수행|사업|활동|경영|업무수행)계획|경력기술|(?:신|편)?입학원서|입사지원서|이력서')
SERIAL = re.compile(r'(?:서식|붙임|별지|별첨|양식|form)(?:제)?[0-9]+',re.I)
LINK = re.compile(r'및|와|과|[&·ㆍ∙‧/,(]|하고')
EXCLUDE = re.compile('목록|목차|제출서류|준비서류|작성예|작성요령|유의사항|체크리스트|첨부서류|안내사항')

def parts(text):
    return list(dict.fromkeys('학업계획' if x=='수학계획' else x for x in PART.findall(text)))

def relations(texts):
    """Require an adjacent child or an uninterrupted prefix of ordered children."""
    headers=[re.sub(r'\s+','',t[:160]) for t in texts]
    out=['none']*(len(headers)-1)
    for i,t in enumerate(headers):
        lead=t[:56]
        matches=list(PART.finditer(lead))
        if len(matches)<2 or EXCLUDE.search(t[:90]) or matches[0].start()>30:
            continue
        gap=lead[matches[0].end():matches[1].start()]
        if len(gap)>8 or not LINK.search(gap):
            continue
        parent=parts(lead)
        if len(parent)<2:
            continue
        pos=0
        for j in range(i+1,min(len(headers),i+1+len(parent))):
            h=headers[j][:48]
            match=PART.search(h)
            if not match or match.start()>10 or EXCLUDE.search(h):
                break
            child=parts(h)
            if j==i+1 and child[0]==parent[1]:
                pos=1
            if parent[pos:pos+len(child)]!=child or child==parent:
                break
            if SERIAL.search(h):
                out[j-1]='serial'
                break
            out[j-1]='ordered' if j>i+1 or pos==1 else 'first'
            pos+=len(child)
            if pos==len(parent):
                break
    return out

def revise(r,*,merge=True,rank=True):
    result=[]
    for b,w,rel,z in zip(r['prior80'],r['window'],r['relation'],r['z'],strict=True):
        e=dict(b,flags=list(b['flags']))
        if rel in ('ordered','first') and b['split']:
            agree=min(w['single'],w['context'])>=.5
            e['flags'].append('parent_child')
            if agree:
                e['flags'].append('correlated_split')
            e.update(review=True,decision=None)
            if rank:
                e['priority']=round(e['priority']+2+int(agree),8)
            if merge and rel=='ordered':
                e.update(split=0,reason='ordered_child')
                if z>=0 and 'primary_conflict' not in e['flags']:
                    e['flags'].append('primary_conflict')
        result.append(e)
    return result
