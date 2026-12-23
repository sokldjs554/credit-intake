"""Evidence conflict is a reason to review. A page title alone cannot flip a split."""
import re
from math import isfinite

LABEL=re.compile(r'^[^가-힣0-9]{0,4}(?:별지|서식|붙임|양식|별첨|첨부|공통|별표)[제호\W_]{0,6}([0-9]+(?:-\d+)?)')
BLOCK=re.compile(r'소개서|기술서|인적사항|현황표|인력현황|희망사항|진단표|진단서|평가표|점검표|의향서|이력서|개요서|명부|추첨표|동의서|확인서|계획서|신청서(?!류)|각서|서약서|확약서|증명서|추천서|청구서|보고서|계약서|내역서')
PLAN=re.compile('계획서|요약서|추진계획|사업개요')
APP=re.compile('신청서(?!류)|지원서|신청양식')
CONT=re.compile(r'^(?:[①-⑳Ⅰ-Ⅹ]|[IVX]{1,4}[.]|제?[1-9][.）)조]|작성요령|작성시|유의사항|목차|사업비|구분|※)')


def context(text):
    out=[]
    for a,b in zip(text,text[1:]):
        prev,cur=LABEL.match(a),LABEL.match(b)
        x=a[prev.end():] if prev else a
        y=b[cur.end():] if cur else b
        x,y=[re.sub('[^가-힣a-zA-Z0-9]','',s[:65]) for s in (x,y)]
        repeated=len(y)>=9 and y[:9]==x[:9]
        block=BLOCK.search(b[:46])
        out.append(dict(index=bool(cur),new_number=bool(cur and prev and prev[1]!=cur[1]),
                        form=bool(block),body=bool(CONT.search(b[:18])),
                        shared=repeated,annex=bool(APP.search(a[:62]) and PLAN.search(b[:48])),
                        start=bool(re.search('접수번호|개인정보|서명란|인적사항',b[:30]))))
    return out


def propose(z,w,h,c):
    if not isfinite(z) or not isfinite(w):
        raise ValueError('nonfinite logit')
    raw=int(z>=0)
    number=c['index'] or h['strict_number'] or h['front']
    back=h['same'] or h['back']
    title=h['heading'] or c['form']
    clear=number and not back and not h['continued'] and not h['section']
    split=raw
    reason='model'
    if clear and (title or c['new_number'] or h['front']):
        split,reason=1,'explicit_form'
    flags=[]
    if split!=raw:
        flags.append('override')
    if raw!=int(w>=0):
        flags.append('model_disagreement')
    if h['empty']:
        flags.append('weak_text')
    if number and back:
        flags.append('contradictory_markers')
    if split:
        if back or c['body'] or h['section'] or h['continued']:
            flags.append('possible_continuation')
        if not clear and not (h['legal'] and not h['repeat']):
            flags.append('unnumbered_split')
    elif not back:
        if number or h['number'] or c['start']:
            flags.append('possible_start')
        if title and not c['body'] and not h['continued']:
            flags.append('unresolved_title')
        if h['close'] and not c['body']:
            flags.append('after_signature')
    if not clear and (c['annex'] or (c['shared'] and title)):
        flags.append('ambiguous_scope')
    if abs(z)<1.8 and not clear:
        flags.append('small_margin')
    return dict(raw=raw,split=split,reason=reason,flags=flags,review=bool(flags),
                decision=None if flags else split)


def decide(row):
    return [propose(z,w,h,c) for z,w,h,c in
            zip(row['z'],row['order'],row['h'],row['ctx'],strict=True)]


def priority(e,z):
    """Retrospective equal-size queue, not permission to remove a review."""
    return (e['review'],len(e['flags']),-abs(z))
