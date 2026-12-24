"""Boundary and review policy. Uses only input features available at inference."""
import re

def features(texts):
    pages=[]
    for raw in texts:
        top=raw[:100]
        title=re.sub('[^가-힣]','',top)
        def has(exp,n=32):
            return bool(re.search(exp,title[:n]))
        pages.append(dict(
            serial=bool(re.match(r'^[^가-힣\d]{0,4}(?:(?:서식|별지|별첨|붙임|양식|첨부|필수)[제호\W_]{0,5}\d|\d{1,2}[-–]\d{1,2}[「『【]|[【\[]\d{1,2}[】\]])',top)),
            budget=has('^(?:사업비|자금|예산|소요예산|소요자금|경비)(?:집행|사용|운용|조달|편성)?(?:계획|산출)|^소요예산'),
            details=has('총사업비|산출근거|재원조성|세부항목|자금조달|세부사업|예산편성',60),
            section=has('세부사업|세부추진|세부운영|세부내용|추진일정|상권분석|지원필요성|세부계획|개발목표|시장성|사업화계획'),
            plan=has('사업계획서|운영계획|참가계획서|창업계획서|사업계획안',47),
            application=has('신청서(?!류|를|에)',46),
            title=has('확약서|서약서|이행각서|신청서|동의서|확인서|협약서|소개서|계획서|보고서|추천서|설명서|조사지|계약서|증명서',45),
            separate=has('^(?:참가계획서|참가서약서|이행각서|지원자격확인서|참여서약서|정보활용동의서|청렴이행각서|개인정보수집|중복지원금지|신청자격확인서)'),
            identity=has('기업명|단체명|접수번호|신청인|대표자명|업체명|사업자등록번호|신청기업|생년월일',60),
            short=len(re.findall('[가-힣]',top[:45]))<8,
            placeholder=has('필수제출|증빙서류|첨부자료|등본|사본|이력서|증명서',26)))
    return pages

def select(r,protect=True):
    """Gate the optional second OCR, independent of the comparand's output."""
    reasons=[]
    for i,p in enumerate(r['topics']):
        prior=r['prev'][i-1] if i else None
        if not r['ocr']:
            why='native'
        elif p['placeholder'] or p['short']:
            why='weak_read'
        elif protect and p['serial'] and prior and prior['split'] and r['z'][i-1]<0:
            why='reverse_check'
        elif p['serial'] and (not prior or prior['split']):
            why='readable_index'
        elif prior and (not prior['split'] and (p['title'] or p['identity']) or
                        prior['split'] and not (p['title'] or p['serial'])):
            why='role_mismatch'
        elif prior and prior['review'] and (abs(r['z'][i-1])<1 or p['budget']):
            why='ambiguous'
        elif p['application'] or (i and r['topics'][i-1]['application']):
            why='front_back'
        else:
            why='clear'
        reasons.append(why)
    return reasons

SKIP={'native','readable_index','clear'}

def propose(r,inputs):
    """Separate decision evidence from priority. Never clear an inherited hold."""
    pages=r['topics']
    if len(pages)!=len(r['z'])+1 or len(r['evidence'])!=len(pages):
        raise ValueError('page length')
    result=[]
    for i,(prior,z) in enumerate(zip(inputs,r['z'],strict=True),1):
        left,p=pages[i-1:i+1]
        q=r['evidence'][i]
        anchor=p['serial'] or q['number']>0
        back=q['back'] or r['markers'][i]['back']
        earlier=pages[max(0,i-3):i]
        context=left['section'] or left['plan'] or any(x['plan'] for x in earlier)
        inner=p['budget'] and context and not anchor and not p['identity']
        separate=(p['separate'] and (left['application'] or anchor or q['number']) or
                  anchor and p['title'] and not p['section'] or
                  q['pledge'] and p['short'] and prior['start']>=.65 and not left['plan'])
        split=prior['split']
        reason='keep'
        flags=list(prior['flags'])
        if inner and p['details'] and not q['conflict'] and not back:
            split,reason=0,'plan_detail'
        elif not split and not (back or inner or q['conflict'] or q['reference'] or q['consent']) and separate:
            split,reason=1,'distinct_form'
        if split!=prior['split']:
            flags.append(reason)
        if split!=int(z>=0) and 'primary_conflict' not in flags:
            flags.append('primary_conflict')
        priority=prior['priority']
        if split and (inner or (p['section'] and not anchor and not p['identity'])):
            flags.append('possible_inner')
            priority+=1.1
        if not split and not (back or inner) and (anchor or p['separate'] or p['title'] and not p['section']):
            flags.append('possible_start')
            priority+=1.05
        if split and anchor and p['title'] and not (back or q['conflict']):
            priority*=.45
        if split!=prior['split'] and not (inner and p['details']):
            priority+=.15
        result.append(dict(split=split,reason=reason,flags=flags,review=bool(flags),
                        decision=None if flags else split,priority=round(priority,7),start=prior['start']))
    return result
