"""Print only flagged items from model records. No answer key or source access."""
import argparse
from pathlib import Path
from audit53 import rows
from audit58 import table
from .plan import R


def queue(stream,group=None):
    for r in stream:
        label=('long_' if r['packet']>14 else '')+r['variant']
        if group is not None and label!=group:
            continue
        for i,e in enumerate(r['outputs'],2):
            if e['review']:
                yield dict(group=label,packet=r['packet'],left=i-1,right=i,
                           p_model=e['p'],split=e['split'],reason=e['reason'],
                           flags='|'.join(e['flags']),risk=e['risk'],decision=None)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--group')
    parser.add_argument('--input',type=Path,default=R/'candidate.jsonl')
    args=parser.parse_args()
    items=list(queue(rows(args.input),args.group))
    if items:
        print(table(items),end='')
