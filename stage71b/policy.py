"""Distinguish a dependent roster from an independent form and keep primary corrections auditable."""
import re
from stage71.policy import INDEX

def signals(texts):
    def clean(s):
        return re.sub('[^가-힣]','',s[:64])
    out=[]
    for left,right in zip(texts,texts[1:]):
        a,b=clean(left),clean(right)
        common=any(b[k:k+5] in a for k in range(len(b)-4))
        roster=bool(re.search('명단|명부|참가자리스트',b[:28]))
        out.append(dict(common=common, roster=roster,
                        application=bool(re.search('신청서|지원서|신청양식',a)),
                        linked=bool(re.search('신청자|신청인|참여자|수강자|참석자|참가자',b[:25])),
                        attachment=bool(re.search('첨부자료|첨부서류|증빙사진|증빙자료',b[:12])),
                        marker=bool(INDEX.match(right)),
                        back=bool(re.search('뒤쪽|뒷면|뒤면|쪽중[2-9]쪽',right[:25]))))
    return out

def refine(r):
    ans=[]
    for j,(a,b,z,f,h,c) in enumerate(zip(r['guard'],r['first71'],r['z'],r['link'],r['h'],r['ctx'],strict=True)):
        split=b['split']
        reason=b['reason']
        flags=list(b['flags'])
        indexed=f['marker'] or h['strict_number'] or c['index'] or h['front']
        dependent=f['roster'] and f['linked'] and f['application'] and f['common']
        if dependent and not indexed:
            split,reason=0,'dependent_roster'
        if (f['roster'] or f['attachment']) and not indexed:
            flags.append('possible_enclosure')
        if f['back'] and split:
            flags.append('backside_conflict')
        if split!=b['split']:
            flags.append('linked_change')
        if split!=int(z>=0) and 'primary_conflict' not in flags:
            flags.append('primary_conflict')
        # Use the baseline queue, including for an edge fixed by a new proposal.
        priority=a['priority']
        if dependent and not indexed:
            priority+=.70
        ans.append(dict(split=split,reason=reason,flags=flags,review=bool(flags),
                        priority=round(priority,7),start=b['start'],decision=None if flags else split))
    return ans
