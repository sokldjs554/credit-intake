"""Review list with no true splits."""
from .plan import R
from audit60 import rows,table


def queue(stream):
    for r in stream:
        if r['group']=='repeat':
            continue
        for j,e in enumerate(r['outputs'],2):
            if e['review']:
                yield dict(group=r['group'],packet=r['packet'],left=j-1,right=j,proposal=e['split'],
                           risk=e['risk'],reason=e['reason'],flags='|'.join(e['flags']),decision=None)


if __name__=='__main__':
    print(table(list(queue(rows(R/'new.jsonl')))),end='')
