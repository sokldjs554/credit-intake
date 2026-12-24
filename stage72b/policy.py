"""Check for front/back evidence and independent, unnumbered form titles."""
import re

def markers(texts):
    out=[]
    for t in texts:
        top=t[:100]
        title=re.sub('[^가-힣]','',top)
        out.append(dict(front='앞면' in top[:45],back='뒷면' in top[:45],
            product=bool(re.match('^.{0,10}제품(?:설명서|소개서)(?:기업명|업체명|회사명|양식|$)',title)),
            plan=bool(re.match('^.{0,10}참가사업계획서',title)),
            undertaking=bool(re.search('참가확약서(?:당사|본인|우리|$)',title)),
            comparison=bool(re.match('^.{0,10}계획서수정전후대비표',title)),
            subform=bool(re.search(r'(?:붙임|서식|별첨)\d{1,2}[-–]\d{1,2}.{0,4}사업계획서',top[:25])),
            inquiry=bool(re.match('^개인신용정보조회동의서',title))))
    return out

def refine(r):
    out=[]
    annotations=r['markers']
    if len(annotations)!=len(r['evidence']):
        raise ValueError('missing cues')
    for j,(prior,z,p) in enumerate(zip(r['a72'],r['z'],r['evidence'][1:],strict=True),1):
        m=annotations[j]
        left=annotations[j-1]
        back=p['back'] or m['back']
        corroborated=left['front'] or (p['number'] and z<0) or (p['app'] and r['evidence'][j-1]['app'])
        heading=(m['product'] or m['undertaking'] or m['subform'] or m['inquiry']
                 or m['comparison'] or (m['plan'] and left['product']))
        flags=list(prior['flags'])
        split=prior['split']
        reason='retain72'
        if back and corroborated and not heading:
            split,reason=0,'verified_reverse'
        elif heading and not back and not p['conflict']:
            split,reason=1,'standalone_form'
        changed=split!=prior['split']
        if changed:
            flags.append(reason)
        if back and split:
            flags.append('reverse_conflict')
        if split!=int(z>=0) and 'primary_conflict' not in flags:
            flags.append('primary_conflict')
        score=prior['priority']+1.2*(back and split)+.45*(heading and not split)
        out.append(dict(split=split,reason=reason,flags=flags,review=bool(flags),priority=round(score,7),
                        decision=None if flags else split,start=prior['start']))
    return out
