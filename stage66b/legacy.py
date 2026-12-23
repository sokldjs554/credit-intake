"""Replay earlier unflagged errors without touching the new evaluation."""
import json
from audit60 import rows,table
from stage66.plan import R as A
from stage65.plan import R as OLD
from .plan import R
from .policy import decide,anchored


def trace():
    policy=json.loads((R/'policy.json').read_bytes())
    output=[]
    for label,folder,features,second in [
            ('65',A,A/'dev.jsonl',OLD/'sequence.jsonl'),
            ('66A',R,A/'candidate.jsonl',A/'prior.jsonl')]:
        source={(x['variant'],x['packet']):x for x in rows(features)}
        weighted={(x['variant'],x['packet']):x for x in rows(second)}
        for ref in json.loads((folder/'regression.json').read_bytes()):
            key=ref['variant'],ref['packet']
            j=ref['right']-2
            row=dict(source[key],second=weighted[key]['logits'])
            if label=='65':
                old=weighted[key]['outputs'][j]
            else:
                old=row['outputs'][j]
            if old['review']:
                raise ValueError('expected original unflagged error')
            items=decide(row,policy)
            e=items[j]
            strict=anchored(row,items)[j]
            output.append(dict(stage=label,variant=key[0],packet=key[1],right=j+2,
                               fixed=int(e['split']!=old['split']),review=int(e['review']),
                               silent=int(e['split']==old['split'] and not e['review']),
                               strict_review=int(strict['review']),reason=e['reason'],flags='|'.join(e['flags'])))
    return table(output)


if __name__=='__main__':
    print(trace(),end='')
