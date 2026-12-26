"""Post-freeze diagnostic comparisons. These do not choose a model."""
import json
from .audit import R,audit,read,old,plan
from .policy import select,apply_votes,key


def review(folder,spec):
    report,rows,_=audit(folder/'proposals.jsonl',spec)
    output={}
    for v in report['groups']:
        group=[x for x in rows if x['condition']==v]
        k=len(group)//5
        def without_net(x):
            return -(x['priority']-.24*x['risk']),key(x)
        rules=sorted([x for x in group if x['blocked']],key=without_net)
        output[v]=dict(rules_only_outside=sum(x['error'] for x in rules[k:])+
                      sum(x['error'] for x in group if not x['blocked']))
        if v!='original':
            continue
        picks=select(group,2)
        selected=[x for x in group if key(x) in picks]
        output[v].update(selected=[dict(packet=x['packet'],right=x['right'],error=x['error'],
                         old=x['original'],current=x['rank']) for x in selected])
        if spec is plan:
            for view in ('full','detail'):
                votes={key(x):x['answer'] for x in read(folder/'vlm.jsonl') if x['view']==view}
                shortlist=apply_votes(group,votes)
                output[v][view]=dict(outside=sum(x['error'] for x in group if key(x) not in shortlist),
                                    changed=sum(x['shortlist'] and key(x) not in shortlist for x in group))
    return output


if __name__=='__main__':
    print(json.dumps(dict(dev=review(R.parent/'96',old),external=review(R,plan)),indent=2))
