"""Recreate the pending queue from inference alone, with no answer keys."""
from argparse import ArgumentParser
from pathlib import Path
from audit64 import R, rows, table


def pending(stream, group=None):
    items=[]
    for row in stream:
        i=row['packet']
        label=('long_' if i==11 else '')+row['variant']
        if group and group!=label:
            continue
        for right,e in enumerate(row['outputs'],2):
            if e['review']:
                items.append(dict(group=label,packet=i,left=right-1,right=right,
                                  p_start=e['p'],proposal=e['split'],decision=None))
    return items


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--input',type=Path,default=R/'fusion.jsonl')
    p.add_argument('--group')
    args=p.parse_args()
    items=pending(rows(args.input),args.group)
    if items:
        print(table(items),end='')
