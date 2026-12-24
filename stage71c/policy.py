"""Numbered reference and consent package checks. No name or source-specific rules."""
import re
from stage71.policy import INDEX

def signals(texts):
    """Track explicit package headings, ending on a new identifier or unrelated title."""
    out=[]
    bundle=False
    for j,s in enumerate(texts):
        top=s[:55]
        number=bool(INDEX.match(top) or re.match(r'^\W{0,3}(?:[①-⑳]|[0-9]{1,2}[】\]])',top))
        consent=bool(re.search(r'서약서|동의서|제공동의|개인정보수집|정보제공서약',top))
        combined=bool(re.search(r'(?:동의서|협약서)(?:및|[ㆍ·,･])?서약서|서약서및동의서',top))
        ref=bool(re.match(r'^\W{0,3}참고(?:자료)?[.\]】\-]?\d{1,2}(?!\d)',top))
        inside=bool(bundle and consent and not number and not ref and not combined)
        if j:
            out.append(dict(number=number,consent=consent,inside=inside,ref=ref,
                            part=bool(re.search(r'쪽중[2-9]쪽|\(뒷면\)|\(뒤쪽\)',top)),
                            list_section=bool(re.match(r'^[2-9][.]?[^0-9]{1,15}명단',top))))
        bundle=combined or inside
    return out

def refine(r):
    out=[]
    for e,f,link,z in zip(r['second71'],r['scope'],r['link'],r['z'],strict=True):
        split,reason=e['split'],e['reason']
        flags=list(e['flags'])
        if f['ref']:
            split,reason=1,'numbered_reference'
        elif f['inside']:
            split,reason=0,'consent_series'
        elif not f['number'] and (f['part'] or f['list_section'] and z<0):
            split,reason=0,'internal_section'
        if f['inside'] or (f['consent'] and not f['number']):
            flags.append('consent_scope')
        if f['ref'] or split!=e['split']:
            flags.append('scope_check')
        if split!=int(z>=0) and 'primary_conflict' not in flags:
            flags.append('primary_conflict')
        priority=e['priority']
        if f['inside'] or f['ref'] or split!=e['split']:
            priority+=.55
        if split and not f['number'] and f['consent'] and not f['inside']:
            priority+=.25
        out.append(dict(split=split,reason=reason,flags=flags,review=bool(flags),
                        priority=round(priority,7),start=e['start'],decision=None if flags else split))
    return out
