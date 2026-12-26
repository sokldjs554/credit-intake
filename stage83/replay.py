"""Compare the original 82b predictions and the guarded reset, including repeat runs."""
import json,sys
from pathlib import Path
from stage82b.plan import jobs,R
from .reset import revise

def check(src):
    rows=[]
    with src.open() as f,(R/'output.jsonl').open() as ref:
        for (v,i,s,g),r,b in zip(jobs(),map(json.loads,f),map(json.loads,ref),strict=True):
            if (r['packet'],r['group'])!=(i,v) or any(r[k]!=b[k] for k in ('new','window','relation','evidence82')):
                raise ValueError('inconsistent replay')
            y=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            old=r['new'];new=revise(r)
            changes=[dict(right=j,actual=t,before=a['split'],after=c['split'],review=c['review'],
                          left_code=r['evidence82']['pages'][j-2]['code'],right_code=r['evidence82']['pages'][j-1]['code'],
                          context=r['window'][j-2]['context'],single=r['window'][j-2]['single'])
                     for j,(a,c,t) in enumerate(zip(old,new,y,strict=True),2) if a!=c]
            def wrong(arr):return sum(o['split']!=t for o,t in zip(arr,y))
            rows.append(dict(group=v,packet=i,n=len(y),before=wrong(old),after=wrong(new),changes=changes))
    return rows
if __name__=='__main__':
    print(json.dumps(check(Path(sys.argv[1])if sys.argv[1:]else R/'output.jsonl'),indent=2,ensure_ascii=False))
