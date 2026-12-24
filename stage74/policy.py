"""Recover missing form labels without using a packet ID, source or test condition."""
import re
from stage72.policy import number
from stage73.policy import select, SKIP

def proof_hint(t):
    return bool(re.search('등록증|고유번호증|필수[0-9]',t[:24]))

def routes(r):
    out=select(r)
    for i,why in enumerate(out):
        if i and r['ocr'] and why in SKIP and r['proof_hint'][i] and not r['prev'][i-1]['split']:
            out[i]='proof_label'
    return out

def needs_block(line,reason):
    if reason=='reverse_check':
        return True
    if number(line):
        return False
    return len(re.findall('[가-힣]',line))<9 or (
        reason in ('role_mismatch','weak_read','front_back','proof_label') and
        bool(re.search('신청서|협약서|서약서|계획서|동의서|확약서|등록증|소개서',line[:42])))

def cues(text,read):
    views=[text[:65],read[3][:65],read[4][:65]]
    ids=set()
    for t in views:
        m=re.match(r'^[^가-힣\d]{0,4}필수[제\W_]{0,3}([1-9]\d?)(?!\d)',t)
        if m:
            ids.add(int(m[1]))
    titles=[re.sub('[^가-힣]','',t) for t in views]
    def has(rx,n=28):
        return any(re.search(rx,t[:n]) for t in titles)
    return dict(required=sorted(ids),
        proof=has('등록증|고유번호증|납세증명서',18),
        form=has('소개서|서약서|동의서|확약서|등록증|증명서|신청서|협약서'),
        agreement=has('서약서|협약서|확약서'),
        plan=has('사업계획서|창업계획서'),
        likely_plan=has('^사업계획',10) and has('제품개발계획|사업목표|사업개요',45),
        chapter=any(re.match(r'^(?:[ⅡⅢⅣⅤⅥ]|I[ILV]{1,3})[.\W_]{0,3}(?:창업|사업)[.\W_]?계획서',t) for t in views),
        subsection=has('창업동기|사업목표|아이템개요',42))

def adjust(r):
    items=[]
    for i,(b,z,c) in enumerate(zip(r['legacy'],r['z'],r['signals74'][1:],strict=True),1):
        q=r['evidence'][i]
        left=r['topics'][i-1]
        p=r['topics'][i]
        back=q['back'] or r['markers'][i]['back']
        nums=set(c['required'])
        if q['number']:
            nums.add(q['number'])
        conflict=q['conflict'] or len(nums)>1
        anchor=bool(nums) or p['serial']
        inner=c['chapter'] and c['subsection'] and not anchor and not p['identity']
        plan_start=(c['plan'] or c['likely_plan']) and (left['application'] or r['evidence'][i-1]['app'])
        split=b['split']
        flags=list(b['flags'])
        score=b['priority']
        reason='keep74'
        if conflict:
            flags.append('label_conflict')
            score+=1.6
        elif not back and not q['reference']:
            if inner:
                split,reason=0,'numbered_chapter'
            elif c['required'] and c['form']:
                split,reason=1,'required_form'
            elif q['number'] and c['agreement'] and not p['section']:
                split,reason=1,'numbered_agreement'
            elif plan_start and not (p['budget'] or p['section'] or c['chapter'] or q['consent']):
                split,reason=1,'plan_after_application'
        if split!=b['split']:
            flags.append(reason)
            score+=.65
        if split!=int(z>=0) and 'primary_conflict' not in flags:
            flags.append('primary_conflict')
        if not split and not back and (c['proof'] or c['required'] or (plan_start and not inner)):
            flags.append('unresolved_heading')
            score+=1.4
        if not split and c['form'] and not back and not (q['reference'] or q['consent']):
            if not flags:
                flags.append('possible_form')
            score+=.5
        items.append(dict(split=split,reason=reason,flags=flags,review=bool(flags),
                          decision=None if flags else split,priority=round(score,7),start=b['start']))
    return items
