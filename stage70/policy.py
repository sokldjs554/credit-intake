"""Make bounded proposals. No automatic release on any disagreement."""
from math import isfinite

def decide(r,*,auxiliary=True,protect=True):
    scan=bool(r['ocr'])
    if r['mode']!=('scan' if scan else 'native'):
        raise ValueError('wrong specialist')
    scores=r['scores' if auxiliary else 'plain']
    ans=[]
    for j,((p,a),z,h,c,old) in enumerate(zip(scores,r['z'],r['h'],r['ctx'],r['layout'],strict=True)):
        if not (isfinite(z) and 0<=p<=1 and 0<=a<=1):
            raise ValueError('invalid model output')
        if not auxiliary:
            a=0
        raw=int(z>=0)
        split=old['split']
        reason='previous'
        index=h['strict_number'] or h['front'] or c['index']
        back=h['back'] or h['continued'] or h['section']
        title=h['heading'] or c['form'] or h['legal']
        body=c['body'] or h['section']
        # Resolve only when sequencing and the visible page support the same interpretation.
        if not split and not back and not body and a<.55:
            if p>=.74 and (title or index) and (not h['same'] or p>=.94):
                split,reason=1,'corroborated_start'
        if split and not index and p<=.09 and (a>=.72 or body or h['preview']):
            split,reason=0,'continuation'
        if protect and split!=raw:
            if not raw and not index and (body or p<.52 or a>.56):
                split,reason=raw,'retain_continuation'
            if raw and not back and not h['same'] and p>.39 and a<.55:
                split,reason=raw,'retain_start'
        flags=list(old['flags'])
        if split!=raw:
            flags.append('primary_disagreement')
        if split!=old['split']:
            flags.append('changed')
        risk=(1-p) if split else p
        if risk>=.18 or (split and a>.65):
            flags.append('sequence_conflict')
        # The OCR header can disappear even when both old models agree strongly.
        left=[x['index'] for x in r['ctx'][max(0,j-2):j]]
        right=[x['index'] for x in r['ctx'][j+1:j+3]]
        gap=scan and not split and not body and not back and not index and any(left) and any(right)
        if gap:
            flags.append('missing_index')
        weak=scan and not split and not back and not body and not index and not title
        if weak and (p>=.04 or h['prev_title'] or h['close']):
            flags.append('scan_gap')
        if h['same'] and index and title and not back:
            flags.append('number_conflict')
        # Priority is a score for sorting the review queue, not an error probability.
        priority=risk+.6*gap+.38*('scan_gap' in flags)+.23*('number_conflict' in flags)
        priority+=.18*(not index and not split and title and not body)+.14*(split!=raw)
        priority+=.14*(not index and split and not h['legal'])
        priority+=.08*min(3,len(flags))
        ans.append(dict(split=split,reason=reason,flags=flags,review=bool(flags),
                        priority=round(priority,7),decision=None if flags else split))
    return ans
