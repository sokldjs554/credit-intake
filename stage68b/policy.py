"""A cover needs positive evidence. Block release on disagreement, even for a repair."""
import re
from stage68.policy import propose as guard


def structure(text):
    results=[]
    for a,b in zip(text,text[1:]):
        title=b[:54]
        results.append(dict(
            official=bool(re.search(r'별지.{0,10}서식',title) and re.search(r'제1쪽|제쪽1|앞쪽|앞면',b[:95])),
            first=bool(re.match(r'^[^가-힣0-9]{0,3}(?:사업계획서|[가-힣]{1,4}사업계획서)',title)
                       and re.search('작성일|기업명|업체명|대표자|년월일|20[0-9]{2}',b[:160])),
            subform=bool(re.match(r'^[0-9](?:-[0-9])?[가-힣]',title) and
                         re.search('실적|확인서|소개서|이력|내역서|계획서|동의서|서약서',title[:20])),
            running=bool(re.search('신청서|계획서',a[:60]) and re.search('계획서|요약서|추진계획',title)),
            legal=bool(re.search('서약서|각서|동의서|확약서',title)),
            backside=bool(re.match(r'^.{0,4}(?:뒤쪽|뒤면|뒷면|제[2-9]쪽|제쪽[2-9])',title))))
    return results


def resolve(z,w,h,c,old,s,scan):
    safe=guard(z,w,h,c)
    raw=safe['raw']
    flags=list(safe['flags'])
    split=old['split']
    reason='prior_'+old['reason']
    numbered=c['index'] or h['strict_number'] or h['front']
    # A digit followed by body text may be a chapter inside the same form.
    starts=s['official'] or (s['subform'] and (c['form'] or h['heading']))
    if s['subform'] and not starts:
        flags.append('possible_subform')
    if safe['split']!=raw or (starts and not s['backside'] and not h['same']):
        split,reason=1,'visible_index'
    elif raw and w>=0 and h['close'] and not s['backside'] and (c['start'] or s['legal']):
        split,reason=1,'signed_restart'
    elif s['backside'] and not h['front']:
        split,reason=0,'backside'
    elif not numbered and not h['back'] and not h['same']:
        if s['first'] and h['close'] and not h['preview']:
            split,reason=1,'signed_then_cover'
        elif not raw and split and not (s['legal'] or (scan and not (s['running'] or c['body']))):
            split,reason=raw,'keep_primary'
        elif raw and not split and h['heading'] and not (s['running'] or c['body'] or z<1.8 or w<0):
            split,reason=raw,'keep_primary'
    if split!=raw:
        flags.append('override')
    if split!=old['split']:
        flags.append('policy_disagreement')
    if s['running'] and not numbered:
        flags.append('connected_heading')
    if h['same'] and c['shared'] and h['heading'] and not s['backside']:
        flags.append('repeated_heading')
    if old['review'] and (scan or old['risk']>=.133 or not numbered):
        flags.append('prior_warning')
    if scan and not numbered and (h['preview'] or c['form'] or h['prev_title']):
        flags.append('scan_heading')
    flags=list(dict.fromkeys(flags))
    return dict(raw=raw,split=split,reason=reason,review=bool(flags),flags=flags,
                decision=None if flags else split)


def decide(r):
    return [resolve(z,w,h,c,e,s,r['ocr']>0) for z,w,h,c,e,s in
            zip(r['z'],r['order'],r['h'],r['ctx'],r['previous'],r['structure'],strict=True)]
