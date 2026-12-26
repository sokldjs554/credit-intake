"""Separate evaluation from candidate selection. Never remove alerts on a failed trial."""
import csv
import json
from pathlib import Path
from .plan import R


def aggregate(folders):
    edges,docs=[],[]
    for d in folders:
        for name,rows in [('boundaries',edges),('documents',docs)]:
            with (d/(name+'.csv')).open(encoding='utf-8-sig') as f:
                rows.extend(x for x in csv.DictReader(f) if x['mode']=='single')
    if not edges or not docs:
        raise ValueError('empty study')
    out=dict(edges=len(edges),starts=sum(x['truth']=='1' for x in edges),documents=len(docs))
    for k in ['old','net','learned','split']:
        failures=[x for x in edges if x[k]!=x['truth']]
        z=out[k]=dict(over=sum(x[k]=='1' for x in failures),miss=sum(x[k]=='0' for x in failures),
                      errors=len(failures),exact=sum(x[k]=='1' for x in docs),
                      fixed=sum(x['old']!=x['truth']==x[k] for x in edges),
                      lost=sum(x['old']==x['truth']!=x[k] for x in edges))
        if k in ('old','split'):
            flag='before_flag' if k=='old' else 'flag'
            z.update(alerts=sum(x[flag]=='True' for x in edges),
                     silent=sum(x[flag]=='False' for x in failures),
                     correct_flagged=sum(x[flag]=='True' and x['truth']==x[k] for x in edges))
    out.update(released=sum(x['release']=='True' for x in edges),
               removed_errors=sum(x['release']=='True' and x['old']!=x['truth'] for x in edges),
               outside=sum((x['flag']=='False' or x['overflow']=='True') and x['split']!=x['truth'] for x in edges))
    return out


def decision():
    data=aggregate([R/'new'])
    a,b=data['old'],data['split']
    checks=dict(fewer_errors=b['errors']<a['errors'],no_correct_lost=b['lost']==0,
                fewer_correct_flagged=b['correct_flagged']<a['correct_flagged'],
                no_false_clear=data['removed_errors']==0,no_silent=b['silent']==0)
    return dict(development=aggregate([R/k for k in ['dev94','dev100','dev105','external','trial','second','third']]),
                evaluation=data,checks=checks,decision='eligible_for_review' if all(checks.values()) else 'keep_previous',
                automatic_registration=False)


if __name__=='__main__':
    print(json.dumps(decision(),indent=2))
