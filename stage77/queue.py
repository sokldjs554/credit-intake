"""Local review scheduling only. Capacity never changes the frozen policy."""
import argparse
from math import isfinite
from pathlib import Path
from audit60 import rows,table
from .plan import R

def schedule(stream,capacity):
    if type(capacity) is not int or capacity<0:
        raise ValueError('capacity must be a nonnegative integer')
    pending=[]
    seen=set()
    for r in stream:
        key=(r['group'],r['packet'])
        if key in seen:
            raise ValueError('duplicate packet')
        seen.add(key)
        for j,(e,b,z) in enumerate(zip(r['new'],r['baseline'],r['z'],strict=True),2):
            if e['split'] not in (0,1) or not isfinite(e['priority']) or not isfinite(z):
                raise ValueError('invalid proposal')
            must=b['review'] or e['split']!=b['split'] or e['split']!=int(z>=0)
            if not e['review']:
                if must or e['flags'] or e['decision']!=e['split']:
                    raise ValueError('unmarked conflict')
                continue
            if e['decision'] is not None or not e['flags']:
                raise ValueError('review bypass')
            item=dict(group=key[0],packet=key[1],left=j-1,right=j,proposal=e['split'],
                      priority=e['priority'],reasons='|'.join(e['flags']),decision=None)
            pending.append(((e['priority'],-abs(z)),item))
    pending.sort(key=lambda t:t[0],reverse=True)
    return [dict(rank=i,status='review_now' if i<=capacity else 'waiting',**e)
            for i,(_,e) in enumerate(pending,1)]

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('group',choices=['original','reordered','jpeg','low','skew'])
    ap.add_argument('capacity',type=int)
    ap.add_argument('--input',type=Path,default=R/'output.jsonl')
    a=ap.parse_args()
    items=schedule([r for r in rows(a.input) if r['group']==a.group],a.capacity)
    if items:
        print(table(items),end='')
