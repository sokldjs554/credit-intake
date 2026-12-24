"""Categorical evidence only. Do not persist recognized text."""
import re

SERIAL=re.compile(r'^[^가-힣\d]{0,6}(?:(?:붙임|서식|별지|별첨|양식|첨부|별표)[제호\W_]{0,4}(\d{1,2})(?!\d)|제(\d{1,2})호서식)|^[【〔\[](\d{1,2})[】〕\]]')
def number(t):
    m=SERIAL.search(t[:23])
    return int(next(x for x in m.groups() if x)) if m else 0

def evidence(texts,reads):
    result=[]
    for s,(angle,mode,applied,line,block) in zip(texts,reads,strict=True):
        views=[s[:60],line[:60],block[:60]]
        nums=[number(t) for t in views]
        digits=set(nums)-{0}
        def has(expr,n=42):
            return any(re.search(expr,t[:n]) for t in views)
        result.append(dict(angle=angle,mode=mode,aligned=applied,
            number=next(iter(digits)) if len(digits)==1 else 0,
            conflict=len(digits)>1,base_number=nums[0],band_number=nums[1],area_number=nums[2],
            app=has('신청서(?!류|를|의|에)'),consent=has('동의서|개인정보수집'),
            bundle=has(r'협약서.{0,4}서약서|서약서.{0,4}협약서'),pledge=has('서약서'),
            back=has('뒷면|뒤쪽|뒤면|쪽중[2-9]쪽',23),
            placeholder=has('필수제출자료|필수첨부|제출자료부착',18),
            proof=has('신분증|등본|이력서|증빙서류|증명서|사본'),
            credit=has('신용조사서|대출사전심의서|대출상담확인서'),
            annex=has(r'^[^가-힣]{0,4}(?:참고|별첨)[\]】〉>]|유의사항확인서|요구서(?!류|에|를)'),
            codes=has(r'^[^가-힣\d]{0,4}\d{5}(?!\d)',13),
            table=has('분류번호|업종명|산업분류|산업구분')))
    for i,item in enumerate(result):
        # Reference to the application in the consent body, even at packet end.
        prev=re.sub('[^가-힣]','',texts[i-1][:50]).split("신청서")[0] if i else ""
        body=re.sub('[^가-힣]','',texts[i][25:100])
        item['reference']=any(prev[j:j+7] in body for j in range(len(prev)-6))
    return result

def decide(r):
    pages=r['evidence']
    if len(pages)!=len(r['z'])+1:
        raise ValueError('page count')
    out=[]
    for i,(b,z) in enumerate(zip(r['prev'],r['z'],strict=True),1):
        a,p=pages[i-1:i+1]
        n=pages[i+1] if i+1<len(pages) else {}
        num=p['number']
        chain=num and (a['number']==num-1 and num>1 or n.get('number')==num+1)
        inserted=(a['app'] and a['number'] and (n.get('number')==a['number']+1 or p['reference'])
                  and p['consent'] and not num and not p['conflict'])
        dependent=(i>=2 and pages[i-2]['bundle'] and p['pledge'] and not num
                   and not a['number'] and not p['conflict'])
        split=b['split']
        flags=list(b['flags'])
        reason='retain'
        if inserted:
            split,reason=0,'attached_consent'
        elif dependent:
            split,reason=0,'attached_pledge'
        elif p['codes'] and a['table'] and not num:
            split,reason=0,'continuing_table'
        elif num and not p['back'] and (p['credit'] or chain and p['proof']):
            split,reason=1,'serial_title'
        elif not split and p['annex'] and not (p['back'] or p['conflict']):
            split,reason=1,'independent_heading'
        questionable=p['conflict'] or (not split and (p['placeholder'] or (num and not p['back'])))
        if p['conflict']:
            flags.append('number_disagreement')
        if questionable:
            flags.append('uncertain_header')
        if split!=b['split']:
            flags.append(reason)
        if split!=int(z>=0) and 'primary_conflict' not in flags:
            flags.append('primary_conflict')
        priority=b['priority']
        if questionable or (split and p['codes']) or (not split and p['proof'] and p['placeholder']):
            priority+=1.2
        if split and p['pledge'] and not num:
            priority+=.5
        if split and chain and not p['back'] and not p['conflict']:
            priority*=.55
        out.append(dict(split=split,reason=reason,flags=flags,review=bool(flags),
                        decision=None if flags else split,priority=round(priority,7),start=b['start']))
    return out
