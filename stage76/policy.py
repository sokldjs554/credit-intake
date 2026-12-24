"""Recover successive independent form IDs. Never silently release a proposal."""
from stage75.policy import apply, serial


def number(e,roi):
    if e['conflict']:
        return 0
    s=serial(roi['code'])
    return e['number'] or (int(s) if s.isdecimal() else 0)


def revise(r):
    ids=[number(e,a) for e,a in zip(r['evidence'],r['regions'],strict=True)]
    out=[]
    for i,b in enumerate(apply(r),1):
        proposal=dict(b,flags=b['flags'].copy())
        e=r['evidence'][i]
        n=ids[i]
        if not b['split'] and n and not e['conflict']:
            follows=ids[i-1]>0 and n==ids[i-1]+1
            unique=ids.count(n)==1
            body=(e['back'] or e['reference'] or r['markers'][i]['back']
                  or r['signals74'][i]['chapter'] or r['topics'][i]['section']
                  or r['topics'][i]['budget'] or r['markers'][i]['subform']
                  or 'serial_conflict' in b['flags'] or 'label_conflict' in b['flags'])
            if follows and unique and not body:
                proposal.update(split=1,reason='next_form',review=True,decision=None)
                proposal['flags'].append('next_form')
                if r['z'][i-1]<0 and 'primary_conflict' not in proposal['flags']:
                    proposal['flags'].append('primary_conflict')
            elif not body and r['evidence'][i]['number']:
                proposal.update(review=True,decision=None,reason='check_sequence',
                                priority=round(b['priority']+.45,8))
                proposal['flags'].append('check_sequence')
        out.append(proposal)
    return out
