"""Keep a packet pending while any flagged edge is unresolved. No external writes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

def review(pdf,report,answers=None):
    proposal=report['new']
    pairs=proposal['pairs']
    if proposal['pages']!=len(pairs)+1 or not 1<=proposal['pages']<=20:
        raise ValueError('bad page count')
    fingerprint=sha256(pdf).hexdigest()
    key=sha256(json.dumps(report,sort_keys=True,allow_nan=False).encode()).hexdigest()
    identity={'pdf':fingerprint,'report':key}
    if answers is None:
        answers=dict(identity,choices={})
    if any(answers.get(k)!=v for k,v in identity.items()):
        raise ValueError('different packet or inference')
    choices=answers['choices']
    if not isinstance(choices,dict) or set(choices)-{str(i+2) for i in range(len(pairs))}:
        raise ValueError('invalid right page')
    pending=[]
    starts=[1]
    for j,(e,old) in enumerate(zip(pairs,report['guard']['pairs'],strict=True),2):
        if (e['left'],e['right'],old['left'],old['right'])!=(j-1,j,j-1,j):
            raise ValueError('edge order')
        if (e['review']!=bool(e['flags']) or
            (not e['review'] and (old['review'] or e['split']!=old['split'])) or
            e['decision']!=(None if e['review'] else e['split'])):
            raise ValueError('review mismatch')
        value=choices.get(str(j),e['decision'])
        if value is None:
            pending.append(j)
        elif type(value) is not int or value not in (0,1):
            raise ValueError('use 0 or 1')
        elif value:
            starts.append(j)
    ranges=[[a,b-1] for a,b in zip(starts,starts[1:]+[len(pairs)+2])]
    return dict(identity,choices={str(i):choices.get(str(i)) for i in sorted(set(pending)|set(map(int,choices)))},
                remaining=pending,status='waiting' if pending else 'draft',
                proposed_ranges=None if pending else ranges,automatic_registration=False)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('pdf',type=Path)
    p.add_argument('result',type=Path)
    p.add_argument('answers',type=Path,nargs='?')
    a=p.parse_args()
    data=a.pdf.read_bytes()
    report=json.loads(a.result.read_bytes())
    if report.get('pdf')!=sha256(data).hexdigest():
        raise ValueError('not the original PDF')
    print(json.dumps(review(data,report,json.loads(a.answers.read_bytes()) if a.answers else None),indent=2))
