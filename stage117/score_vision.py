"""Keep disagreement as abstention; report recall over all pairs."""
from . import plan
from stage115.vision import parse
import json


def score():
    rows=[]
    pairs=iter(map(json.loads,(plan.R/'vlm.jsonl').read_text().splitlines()))
    for mode,i,s,g in plan.jobs():
        if mode!='original':
            break
        labels=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])
        for j in sorted({2,len(labels)//2+1,len(labels)}):
            votes=[]
            for expected in (True,False):
                x=next(pairs)
                if (i,j,expected)!=(x['packet'],x['right'],x['forward']):
                    raise ValueError('VLM alignment')
                vote=parse(x['raw'])
                if vote is not None and not expected:
                    vote=1-vote
                if x['answer']!=vote:
                    raise ValueError('vote mismatch')
                votes.append(vote)
            rows.append(dict(packet=i,right=j,truth=labels[j-1],normal=votes[0],swap=votes[1],
                             agreed=votes[0] if votes[0]==votes[1] else None))
    if next(pairs,None) is not None:
        raise ValueError('extra responses')
    def stats(group):
        report=dict(pairs=len(group),starts=sum(x['truth'] for x in group))
        for method in ['normal','swap','agreed']:
            held=sum(x[method] is None for x in group)
            correct=sum(x[method]==x['truth'] for x in group)
            report[method]=dict(correct=correct,wrong=len(group)-held-correct,held=held,
                                true_start=sum(x[method]==x['truth']==1 for x in group),
                                true_continue=sum(x[method]==x['truth']==0 for x in group))
        return report
    return dict(primary=stats([x for x in rows if x['packet']<=2]),
                other=stats([x for x in rows if x['packet']>2]),all=stats(rows),rows=rows)


if __name__=='__main__':
    print(json.dumps(score(),indent=2))
