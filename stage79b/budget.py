"""Read-only budget view. No answer labels are consulted."""
import argparse
import json
from pathlib import Path
from .plan import R
from stage79.queue import schedule,rows

def triage(batch):
    if not batch or len({r['group'] for r in batch})!=1:
        raise ValueError('expected one nonempty condition')
    size=sum(len(r['z']) for r in batch)
    capacity=size//5
    items=schedule(batch,capacity)
    now=[x for x in items if x['status']=='review_now']
    waiting=items[len(now):]
    # A later packet cannot silently bypass review when the daily queue is full.
    blocked=sorted({x['packet'] for x in items})
    return dict(edges=size,capacity=capacity,review_now=now,waiting=waiting,
                blocked_packets=blocked,automatic_registration=False)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('condition',choices=['original','jpeg','low','reordered','skew'])
    ap.add_argument('--input',type=Path,default=R/'output.jsonl')
    a=ap.parse_args()
    print(json.dumps(triage([r for r in rows(a.input) if r['group']==a.condition]),indent=2))
