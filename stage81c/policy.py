"""Missing headline warnings. Do not change a boundary on a weak signal."""
import re,unicodedata
from stage81.policy import clean

def observe(texts):
    out=[]
    for text in texts:
        lead=unicodedata.normalize('NFKC',text[:115])
        t=clean(lead)
        summary=bool(re.search('요약서|계획요약|사업요약|개요서|총괄표',t[:45]))
        opening=bool(re.match(r'^[\s\W_]*(?:1[.、)]|I[.、)]|제1장|제1절|사업계획서|연구계획서|운영계획서)',lead))
        number=re.search(r'(?:서식|별지|첨부|양식)(?:서식)?제?([0-9]{1,3})(?![0-9])',t[:28])
        out.append(dict(summary=summary,opening=opening,code=int(number[1]) if number else None))
    return out

def warn(r):
    out=[]
    if len(r['body'])!=len(r['stage81b'])+1:
        raise ValueError('missing page cues')
    for i,a in enumerate(r['stage81b']):
        b=dict(a,flags=a['flags'].copy())
        left,right=r['body'][i:i+2]
        if not b['split']:
            reset=left['summary'] and right['opening'] and not right['summary']
            codes=left['code'] is not None and right['code'] is not None and left['code']!=right['code']
            if reset or codes:
                b['flags'].append('after_summary' if reset else 'number_transition')
                b.update(review=True,decision=None,priority=round(a['priority']+1,8))
        out.append(b)
    return out
