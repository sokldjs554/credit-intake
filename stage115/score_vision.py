"""Report validity separately from correctness, class balance and trivial guesses."""
import json,sys
from statistics import median
from stage115 import plan as v1
from stage116 import plan as v2
from .vision import parse


def score(module):
    r=module.R
    if module is v1:
        pairs=zip(*[map(json.loads,(r/('vlm-'+name+'.jsonl')).open()) for name in ('old','test')],strict=True)
        names=('whole_yes_no','header_ab')
    else:
        raw=list(map(json.loads,(r/'vlm.jsonl').open()))
        pairs=zip(raw[1::2],raw[::2],strict=True)
        names=('text','header_ab')
    items=[]
    for mode,i,s,g in module.jobs():
        if mode!='original':break
        labels=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])
        for j in sorted({2,1+len(labels)//2,len(labels)}):
            row=dict(packet=i,right=j,truth=labels[j-1])
            for name,x in zip(names,next(pairs),strict=True):
                if (i,j)!=(x['packet'],x['right']):
                    raise ValueError('VLM order')
                if module is v2 and x['visual']!=(name=='header_ab'):
                    raise ValueError('input variant')
                y={'Yes':1,'No':0}.get(x['raw'].strip()) if name=='whole_yes_no' else parse(x['raw'])
                if y!=x['answer']:raise ValueError('parser drift')
                row[name]=y
                row[name+'_ms']=x['ms']
            items.append(row)
    if next(pairs,None) is not None:raise ValueError('extra VLM outputs')
    def stats(rows):
        result={}
        for name in names:
            correct=sum(x[name]==x['truth'] for x in rows)
            held=sum(x[name] is None for x in rows)
            result[name]=dict(correct=correct,wrong=len(rows)-correct-held,hold=held,
                              start=sum(x[name]==1 for x in rows),
                              true_start=sum(x[name]==x['truth']==1 for x in rows),
                              true_continue=sum(x[name]==x['truth']==0 for x in rows),
                              p50_ms=median(x[name+'_ms'] for x in rows))
        return dict(pairs=len(rows),starts=sum(x['truth'] for x in rows),
                    differing=sum(x[names[0]]!=x[names[1]] for x in rows),**result)
    return dict(primary=stats([x for x in items if x['packet']<=2]),
                other=stats([x for x in items if x['packet']>2]),all=stats(items),rows=items)


if __name__=='__main__':
    module={'115':v1,'116':v2}[sys.argv[1]]
    print(json.dumps(score(module),indent=2))
