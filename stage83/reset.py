"""A reset to form one is actionable only with two independent start scores."""
import re
def reset(a,b):
    def serial(t):
        m=re.fullmatch(r'(별지|서식|붙임|별첨)([1-9][0-9]?)',t['code'])
        return (m[1],int(m[2])) if m else ('',0)
    u,n=serial(a)
    v,k=serial(b)
    return bool(u and u==v and n>1 and k==1 and not any(
        b[x] for x in ('guide','back','part','continued')))

def revise(r):
    pages=r['evidence82']['pages']
    out=[]
    for a,l,h,rel,w in zip(r['new'],pages[:-1],pages[1:],r['relation'],r['window'],strict=True):
        b=dict(a,flags=list(a['flags']))
        if not a['split'] and reset(l,h) and rel=='none':
            b.update(review=True,decision=None)
            if min(w['context'],w['single'])>=.90:
                b.update(split=1,reason='form_restart')
                b['flags'].append('form_restart')
            else:
                b['flags'].append('restart_conflict')
        out.append(b)
    return out
