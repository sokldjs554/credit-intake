"""Queue for human review. Includes neither target boundaries nor document text."""
from .plan import R
from audit60 import rows,table


def queue(stream):
    for r in stream:
        if r['group']=='repeat':
            continue
        for j,e in enumerate(r['candidate'],2):
            if e['review']:
                if e['decision'] is not None:
                    raise ValueError('review cannot release a decision')
                yield dict(group=r['group'],packet=r['packet'],left=j-1,right=j,
                           raw=e['raw'],proposal=e['split'],reason=e['reason'],
                           flags='|'.join(e['flags']),decision=None)


if __name__=='__main__':
    print(table(list(queue(rows(R/'output.jsonl')))),end='')
