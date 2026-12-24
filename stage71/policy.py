"""Portable boundary proposal and review ranking. No identifiers or document text in logs."""
import math
import re
from stage69.policy import score
from stage70.policy import decide as previous

INDEX = re.compile(r'^(?:[^가-힣]{0,6})(?:붙임|불임|서식|별지|별첨|양식|첨부|부록)(?:서류|자료|양식)?[제호\W_]{0,5}\d')
TITLE = re.compile(r'(?:요약서|계획서|신청서|기술서|확인서|확약서|서약서|이력서|각서|동의서|설명서|명단|신고서|소개서|보고서|추천서|위임장)(?!류|를|에|의|는|가|로|와|가운데)')
CITATION = re.compile('제출한|작성한|발급한|근거하여|신청서를|신청서에|따라야|제[2-9]조|하여야|할수있')
ANNEX = re.compile('첨부자료|증빙자료|제출서류목록|참고사항|사업요약|참가자명|평가표|평가기준|평가지표')
CONT = re.compile(r'^(?:[^가-힣\d]{0,3})(?:[2-9][.\)]|[나-하][.]|뒤쪽|뒷면|뒤면|작성요령|제[2-9]조)|(?:쪽중[2-9]쪽|\(뒷면\)|다음페이지계속$)')


def cues(text):
    out=[]
    for left,right in zip(text,text[1:]):
        head=right[:48]
        prev=left[:48]
        title=TITLE.search(head)
        prior=TITLE.search(prev)
        out.append(dict(
            index=bool(INDEX.match(head)),
            circled=bool(re.search(r'[➀-➉①-⑩@©]',head[:5])),
            series=bool(re.search('[➀-➉①-⑩@©]',head[:5]) and re.search('[➀-➉①-⑩@©]',prev[:5])),
            short=len(right)<16,
            title=bool(title),early=bool(TITLE.search(head[:17])),
            change=bool(title and prior and title[0]!=prior[0]),
            repeated=bool(title and prior and title[0]==prior[0]),
            reference=bool(CITATION.search(right[:70])),
            annex=bool(ANNEX.search(head)),inner=bool(CONT.search(head)),
            clause=bool(re.search('원금[:：]|채무자|이하[“”‘’]|차주[(:]|이하[가-힣]{1,2}이라',head)),
            terms=bool(re.search('약관|유의사항|준수사항|약정조항',head)),
            continuation=bool(re.search('분기|세부추진|소요예산|추진일정|기재방법|작성방법',head)),
            ragged=len(re.findall('[가-힣]',head))<9,
            form_fields=bool(re.search('기업명|대표자|접수번호|업체명|사업자등록번호|신청인',right[:95])),
            abstract=bool(re.search('사업요약|요약서|개요서',head)),
            plan=bool(re.search('사업계획서',head)),
            number=bool(re.match(r'^\W{0,2}\d{1,2}\W',head))))
    return out


def vector(r,i):
    p,a=r['scores'][i]
    q=r['plain'][i][0]
    f,h,c=r['features'][i],r['h'][i],r['ctx'][i]
    return dict(raw=max(-5,min(5,r['z'][i])),order=max(-5,min(5,r['order'][i])),
                p=p,q=q,inside=a,spread=abs(p-q),scan=bool(r['ocr']),
                **{'h_'+k:h[k] for k in ('strict_number','heading','section','back','same','close','front','prev_title','continued')},
                **{'c_'+k:v for k,v in c.items()},
                **{'f_'+k:f[k] for k in ('end','start','extra','v_top','v_width','v_header_delta','v_gap','v_mass','v_prev_bottom','v_title_center')},
                **r['cues'][i])


def decide(r,model):
    if len(r['cues'])!=len(r['z']):
        raise ValueError('page count mismatch')
    ans=[]
    for i,(guard,plain) in enumerate(zip(r['guard'],previous(r,auxiliary=False),strict=True)):
        x=vector(r,i)
        prob=score(x,model)
        raw=int(r['z'][i]>=0)
        index=x['index'] or x['h_strict_number'] or x['h_front'] or x['c_index']
        body=x['inner'] or x['h_back'] or x['h_continued'] or x['reference'] or x['terms']
        title=x['title'] or x['annex'] or x['c_form']
        split=guard['split']
        reason='unchanged'
        # Preserve earlier repairs unless the primary has corroborating evidence.
        if not split and not body:
            if x['index'] or (x['abstract'] and x['change'] and not x['h_same']):
                split,reason=1,'start_evidence'
            elif raw and x['change'] and not x['repeated'] and prob>=.25:
                split,reason=1,'restore_start'
            elif x['scan'] and prob>=.80 and x['change'] and title and not x['h_same']:
                split,reason=1,'corroborated_title'
        if split and not index and (x['clause'] or (x['reference'] and not x['early'] and not x['form_fields'])):
            split,reason=0,'contract_or_citation'
        if split and not raw and not index and x['scan'] and x['short'] and x['plan']:
            split,reason=0,'short_heading'
        if split!=raw and split!=guard['split']:
            if split and not (x['index'] or x['change']):
                split,reason=raw,'protect_primary'
            if not split and not (x['clause'] or (x['reference'] and not title)):
                split,reason=raw,'protect_primary'
        flags=list(guard['flags'])
        if split!=raw:
            flags.append('primary_conflict')
        if split!=guard['split']:
            flags.append('proposal_changed')
        if plain['split']!=split:
            flags.append('auxiliary_conflict')
        risk=1-prob if split else prob
        if risk>=.24 or (not split and title and not body) or (split and body):
            flags.append('heading_conflict')
        if not index and not body and (abs(x['raw'])<1.6 or (split and not title)):
            flags.append('weak_anchor')
        if x['series'] and not index:
            flags.append('possible_series')
        priority=.42*guard['priority']+.65*risk+.14*x['spread']
        priority+=.25*(split and not index and x['repeated'])+.18*(not split and x['change'])
        priority+=.20*(split and body)+.14*(not split and title and not body)
        priority+=.5*x['series']+.28*(x['short'] and split!=raw)
        if index and split and not body and not x['repeated']:
            priority*=.55
        ans.append(dict(split=split,reason=reason,flags=flags,review=bool(flags),
                        priority=round(priority,7),start=round(prob,7),decision=None if flags else split))
    return ans
