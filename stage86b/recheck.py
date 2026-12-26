import sys,json
from pathlib import Path
from stage86.plan import jobs,R
from stage81.bench import inputs
from .engine import refine,Pool

def run(root,out):
    with (R/'output.jsonl').open() as f,out.open('x') as dst,Pool()as pool:
        for (v,i,s,g),r in zip(jobs(),map(json.loads,f),strict=True):
            if (v,i)!=(r['group'],r['packet']):raise ValueError('order')
            data,_=inputs(s,g,root/'86',v)
            q=refine(data,r,pool)
            print(json.dumps({k:q[k]for k in ('group','packet','observations','final','extra_ms86')}),file=dst,flush=True)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
