"""Derive page-local evidence only. No raw text, source IDs or answer boundaries."""
import re
from unicodedata import normalize
from stage81.policy import clean,TITLES

GUIDE = re.compile(r'(?:작성|기재)(?:요령|방법|안내|지침|예시)')
CODE = re.compile(r'(별지|서식|붙임|별첨)(?:서식)?제?([0-9]{1,3})(?:[-–]([0-9]{1,2}))?(?![0-9])')
PLAN = re.compile(r'요약서(?:[1-9][쪽매장](?:이내|이하)?)?(?:사업|연구|운영)?계획서(?:붙임|첨부|증빙|순으로|순서)')
OPEN = re.compile(r'^[^가-힣0-9]{0,5}(?:1[.)、]|제1장|제1절|I[.])')

def signature(text):
    lead = re.sub(r'\s+', '', normalize('NFKC',text[:150]))
    s = clean(lead)
    m = CODE.search(lead[:24])
    code = (m[1]+m[2]+('-'+m[3] if m[3] else '')) if m and m.start()<6 else ''
    g = GUIDE.search(s[:24])
    name = TITLES.search(s[:g.start() if g else 32])
    return dict(code=code, name=name[0] if name else '', guide=bool(g),
                back='뒷면' in s[:5] or '뒤쪽' in s[:5],
                summary=bool(re.search('계획요약서|사업요약서|연구요약서',s[:43])),
                restart=bool(OPEN.match(lead) and re.search(r'1[.]1[.가-힣)]',lead[:50])),
                appendix='별지' in s[:10], delete='작성완료후삭제' in s[:55],
                part=bool(re.match(r'^[2-9][.、)]',lead)),
                join_title=bool(re.search('개인정보|정보제공|정보수집',s[:46])),
                continued=bool(re.search('제3자제공|수집이용|자격요건확인',s[:35])))

def observe(texts,notice):
    return dict(pages=[signature(t) for t in texts],
                order=[i for i,p in enumerate(notice,1) if PLAN.search(clean(p))])

def evidence(l,r,order):
    both=bool(l['code'] and r['code'])
    changed=both and l['code']!=r['code']
    named=bool(l['name'] and l['name']==r['name'])
    if r['guide']:
        if changed or (l['name'] and r['name'] and not named):
            return 'guide_conflict'
        if both and (r['appendix'] or r['delete'] or named):
            return 'same_form_instructions'
        if not r['code'] and named and not l['guide']:
            return 'named_instructions'
        if r['back'] and not r['code'] and not l['guide']:
            return 'reverse_instructions'
        return 'possible_instructions'
    if l['summary'] and r['restart'] and not r['summary'] and not r['code']:
        return 'listed_body' if order else 'possible_body'
    if l['join_title'] and r['part'] and r['continued'] and not r['code']:
        return 'consent_section'
    if changed and l['code'][:2]==r['code'][:2]:
        return 'number_reset'
    return ''

MERGE={'same_form_instructions','named_instructions','reverse_instructions','consent_section'}

def apply(r):
    sig=r['evidence82']
    pages=sig['pages']
    out=[]
    for left,right,a,rel in zip(pages[:-1],pages[1:],r['stage81c'],r['relation'],strict=True):
        b=dict(a,flags=a['flags'].copy())
        reason=evidence(left,right,sig['order'])
        target=None
        if reason in MERGE:
            target=0
        elif reason=='listed_body' and rel not in ('first','ordered'):
            target=1
        elif reason=='number_reset' and not a['split']:
            target=1 if right['name'] and rel not in ('first','ordered') else None
        warn=(reason in ('possible_instructions','guide_conflict') and a['split'] or
              reason in ('possible_body','number_reset') and not a['split'])
        if target is not None and target!=a['split']:
            b.update(split=target,reason=reason)
            warn=True
        if warn:
            b['flags'].append(reason)
            b.update(review=True,decision=None,priority=round(a['priority']+1,8))
        out.append(b)
    return out
