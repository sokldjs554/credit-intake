"""Replay new crops against the original stage 82 signals, comparing rendered pixels first."""
from pathlib import Path
import sys,json
from stage82.plan import R,jobs
from stage81.bench import inputs
from stage82b.engine import refine,Pool
from stage59.data import render,sha
from audit81 import rows

def run(root,dest):
    with Pool() as pool,dest.open('x') as f:
        for r,(v,i,s,g) in zip(rows(R/'output.jsonl'),jobs(),strict=True):
            assert (r['group'],r['packet'])==(v,i)
            pdf,_=inputs(s,g,root/'82',v)
            x=refine(pdf,r,pool)
            print(json.dumps(dict(group=v,packet=i,reread=x['reread'],extra82b=x['extra82b'],
                pixels=[sha(im.tobytes()) for im in render(pdf)]),separators=(',',':')),file=f,flush=True)
            if x['reread']:print(v,i,x['reread'],flush=True)

if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
