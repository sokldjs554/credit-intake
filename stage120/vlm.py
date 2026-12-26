"""Token accounting is independent of the training code. Ties abstain in restricted decoding."""
from importlib import import_module
from .data import reference


def keys(name):
    for v,i,s,g in import_module('stage'+name+'.plan').jobs():
        if v!='original':break
        cuts=reference(s,g)
        for j in sorted({2,1+(len(cuts)+1)//2,len(cuts)+1}):
            yield i,j,cuts[j-2]


def decide(row,mode):
    if mode=='ridge':
        from math import isfinite
        if not all(map(isfinite,row[mode])):raise ValueError('invalid margin')
        a,b=[int(v>0) if v else None for v in row[mode]]
    elif mode.endswith('_top'):
        a,b=[{'A':1,'B':0}.get(x) for x in row[mode]]
        if b is not None:b=1-b
    else:
        from math import isfinite
        (q,w),(x,y)=row[mode]
        if not all(map(isfinite,(q,w,x,y))):raise ValueError('bad logits')
        a,b=(int(q>w) if q!=w else None),(int(y>x) if x!=y else None)
    return a,b,a if a==b else None


def tally(rows,mode):
    out=dict(n=len(rows),start=sum(r['truth'] for r in rows),correct=0,wrong=0,hold=0,
             disagreement=0,invalid_or_tied=0,predicted_start=0,first_correct=0,reverse_correct=0)
    for row in rows:
        a,b,p=decide(row,mode)
        t=row['truth']
        out['hold' if p is None else 'correct' if p==t else 'wrong']+=1
        out['predicted_start']+=int(p==1)
        out['first_correct']+=int(a==t)
        out['reverse_correct']+=int(b==t)
        out['invalid_or_tied']+=int(None in (a,b))
        out['disagreement']+=int(a is not None and b is not None and a!=b)
    return out


def score(rows,name):
    if [(r['packet'],r['right'],r['truth']) for r in rows]!=list(keys(name)):
        raise ValueError('missing or mislabeled VLM pair')
    modes=['base_top','raw','control','adapter','ridge']
    if name=='120':modes+=['adapted_top','adapted_bf16']
    out={k:tally(rows,k) for k in modes}
    if name=='120':
        a,b=out['base_top'],out['adapted_top']
        out['passes']=b['correct']>a['correct'] and b['wrong']<=a['wrong']
    return out
