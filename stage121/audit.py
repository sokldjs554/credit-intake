"""Score the same inputs as 120b. Never erase overflow to hit capacity."""
from pathlib import Path
from itertools import groupby
import json,sys
from stage86.audit import spans,table
from stage119.audit import read
from stage120.data import reference
from .signals import inputs,packets
from .policy import assess,predict
from .plan import R


def metrics(rows):
    out=dict(n=len(rows),starts=sum(x['truth'] for x in rows))
    for key,flag,urgent in [('proposal','alert','urgent'),('decision121','alert121','urgent121')]:
        bad=[r for r in rows if r[key]!=r['truth']]
        out[key]=dict(errors=len(bad),over=sum(r[key] for r in bad),miss=sum(1-r[key] for r in bad),
            alerts=sum(r[flag] for r in rows),unnecessary=sum(r[flag] and r[key]==r['truth'] for r in rows),
            silent=sum(not r[flag] for r in bad),outside=sum(not r[urgent] for r in bad),
            priority=sum(r[urgent] for r in rows),within20=sum(r[flag] for r in rows)*5<=len(rows))
    out.update(locked=sum(r['locked121'] for r in rows),fixed=sum(r['decision121']==r['truth']!=r['proposal'] for r in rows),
      lost=sum(r['decision121']!=r['truth']==r['proposal'] for r in rows),
      newly_silent=sum(r['truth']!=r['decision121'] and not r['alert121'] and r['alert'] for r in rows),
      marked=sum(r['truth']!=r['proposal'] and not r['alert'] and r['alert121'] for r in rows))
    return out


def dev(rows,cfg):
    return [x for _,g in groupby(rows,key=lambda x:(x['source'],x['condition'],x['packet']))
            for x in assess(list(g),**cfg)]


def evaluate(root):
    cfg=json.loads((root/'threshold.json').read_bytes())
    model=json.loads((root/'forest.json').read_bytes())
    development=dev(read(root/'development.jsonl'),cfg)
    summary={'development':{k:metrics([x for x in development if x['source']==k])
                             for k in ('117','118','119','120','120b')}}
    rows,docs=[],[]
    for v,i,s,g,args in packets('121',root):
        prev,features=inputs(*args)
        for r,z in zip(prev,features,strict=True):r['p121']=predict(z,model)
        trial=assess(prev,**cfg)
        ref=reference(s,g)
        meta=dict(condition=v,issuer=s['issuers'][i-1],packet=i,cohort='fresh' if i<=5 else 'related')
        for y,x in zip(ref,trial,strict=True):
            if x['locked121'] and not x['alert121']:raise ValueError('protection dropped')
            rows.append(dict(**meta,truth=y,**x))
        matches={k:spans([r[k] for r in trial]) for k in ('proposal','decision121')}
        for key,b in zip(g,spans(ref),strict=True):
            docs.append(dict(**meta,key=key,title=s['docs'][key]['title'],**{k:int(b in a) for k,a in matches.items()}))
    def group(e,d):
        m=metrics(e)
        m['docs']=len(d)
        for key in ('proposal','decision121'):m[key]['exact']=sum(x[key] for x in d)
        return m
    summary['all']=group(rows,docs)
    from .frontier import sweep
    summary["budget_counterfactual"]=sweep(rows)
    for k in ('cohort','condition','issuer'):
        summary[k]={v:group([x for x in rows if x[k]==v],[x for x in docs if x[k]==v])for v in sorted({x[k]for x in rows})}
    return summary,rows,docs


def run(root=R,write=False):
    summary,rows,docs=evaluate(root)
    for file,value in [('boundaries.csv','\ufeff'+table(rows)),('documents.csv','\ufeff'+table(docs)),
                       ('result.json',json.dumps(summary,indent=2,ensure_ascii=False)+'\n')]:
        path=root/'test'/file
        if write:
            with path.open('xb') as f:f.write(value.encode())
        elif path.read_bytes()!=value.encode():raise ValueError('drift '+file)
    print(summary['all'])


if __name__=='__main__':run(Path(sys.argv[1]),'--write' in sys.argv)
