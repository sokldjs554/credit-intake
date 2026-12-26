"""Show ranked, unapproved proposals without labels."""
import sys,json
from .plan import R,VARIANTS
from .policy import queue
if __name__=='__main__':
    v=sys.argv[1]
    if v not in VARIANTS:raise ValueError('unknown condition')
    with (R/'output.jsonl').open()as f:
        print(json.dumps(queue([r for r in map(json.loads,f)if r['group']==v]),indent=2))
