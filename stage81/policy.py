"""Recognize form classes, not issuer names. No reference titles, labels or page IDs."""
import re
import unicodedata
from collections import Counter

TITLES=re.compile(
    r'개인(?:신용)?정보[가-힣]{0,15}?동의서|(?:자격요건검증|행정정보공동이용|제삼자제공)동의서|'
    r'장학생(?:의무사항)?참여동의서|[가-힣]{0,7}추천서|'
    r'(?:입주|입학|사업|지원|장학금|장학생|등록|졸업|사용|대출)신청서|'
    r'(?:입사|장학생|입학)지원서|응시원서|입학원서|이력서|자기소개서|경력기술서|'
    r'(?:사업|학업|직무수행|연구|수학|창업|운영|활동)계획서|'
    r'(?:사업능력|사업성|역량|수행능력|자기)평가서|(?:입주|선정)심사표|'
    r'서약서|채용서류반환청구서|학력조회의뢰서|재정보증서|학력조회동의서|'
    r'(?:연장|퇴거)희망원|신원보증서|경력증명서|체크리스트')
SKIP=re.compile('작성요령|작성방법|작성안내|작성예시|작성견본|제출목록|제출서류|목차|구비서류')
LABEL=re.compile(r'(?:서식|붙임|별지|별첨|양식)(?:서식)?제?\d+')
def clean(text):
    return re.sub('[^가-힣0-9]','',unicodedata.normalize('NFKC',text))

def canon(t):
    if t.startswith('개인'):
        return '개인정보동의서'
    if t.endswith('추천서'):
        return '추천서'
    return t

def heading(text):
    t=clean(text[:135])
    m=TITLES.search(t)
    if not m or m.start()>48 or SKIP.search(t[:m.start()]) or SKIP.match(t[m.end():]):
        return ''
    prefix=t[:m.start()]
    if len(prefix)>20 and not LABEL.search(prefix):
        return ''
    if re.search('세부$|작성$|첨부$|제출$|예산$|개요$|항목$|목록$',prefix):
        return ''
    if re.match('및|또는|와|과|에따라|작성시|제출시|에서|에관한',t[m.end():]):
        return ''
    return canon(m[0])

def roster(pages):
    """Require per-item counts, an explicit 'each', or a checked list."""
    found=[]
    for j,page in enumerate(pages,1):
        t=clean(page)
        matches=list(TITLES.finditer(t))
        for k,m in enumerate(matches):
            stop=matches[k+1].start() if k+1<len(matches) else len(t)
            tail=t[m.end():stop][:23]
            if re.match('작성요령|작성방법|작성예시|기재내용',tail):
                continue
            count=re.match(r'(?:(?:서식|별지|붙임|양식)제?[0-9]{1,4}호?)?(?:원본|사본)?(?:각)?[1-9]부',tail)
            if count:
                reason='quantity'
            elif re.match('제출미제출',tail) and '체크리스트' in t:
                reason='checklist'
            else:
                # Text layers can lose the separators between list items.
                span=t[m.end():m.end()+52]
                prefix=span.partition('각1부')
                if not prefix[1] or not prefix[0] or not re.fullmatch(
                        r'(?:(?:및|와|과)?(?:입주신청서|사업계획서|사업능력평가서|이력서|자기소개서|직무수행계획서|경력기술서|응시원서|지원신청서|추천서|개인정보동의서)){0,4}(?:등)?(?:붙임양식)?',prefix[0]):
                    continue
                reason='each'
            found.append(dict(page=j,title=canon(m[0]),basis=reason))
    return found

def revise(r,*,listed=True):
    out=[]
    heads=r['title81'] if listed else r['first_title']
    if len(heads)!=len(r['prior81'])+1:
        raise ValueError('page count')
    available={x['title'] for x in r['list81']} if listed else set()
    linked=available.intersection(heads)
    seen=Counter(heads)
    for i,(a,w,rel,z) in enumerate(zip(r['prior81'],r['window'],r['relation'],r['z'],strict=True)):
        e=dict(a,flags=list(a['flags']))
        h=heads[i+1]
        adjacent=h and heads[i]!=h and rel not in ('ordered','first')
        independent=bool(adjacent and seen[h]==1 and h in linked and len(linked)>=2)
        double=min(w['single'],w['context'])>=.5
        # A visual warning alone never changes a split.
        if not e['split'] and (adjacent or double):
            flags=e['flags']
            if adjacent:
                flags.append('form_heading')
            if double:
                flags.append('two_heads_disagree')
            if adjacent and max(w['single'],w['context'])<.5:
                flags.append('shared_merge_risk')
            if independent:
                flags.append('listed_form')
                e.update(split=1,reason='independent_list_item')
                if z<0 and 'primary_conflict' not in flags:
                    flags.append('primary_conflict')
            e.update(review=True,decision=None,priority=round(e['priority']+1+int(independent),8))
        out.append(e)
    return out
