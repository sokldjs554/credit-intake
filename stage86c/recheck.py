import json,sys
from pathlib import Path
from stage81.bench import inputs
from stage86b.plan import jobs,R
from .engine import refine,Pool

def run(root,out):
    with (R/'output.jsonl').open() as f,out.open('x') as dst,Pool()as pool:
        for (v,i,s,g),r in zip(jobs(),map(json.loads,f),strict=True):
            if (v,i)!=(r['group'],r['packet']):raise ValueError('order')
            pdf,_=inputs(s,g,root/'86b',v)
            q=refine(pdf,r,pool)
            print(json.dumps({k:q[k]for k in ('group','packet','checks','safe','extra_ms86c')}),file=dst,flush=True)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
