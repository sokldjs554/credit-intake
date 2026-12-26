from pathlib import Path
import sys,json
from stage81.bench import inputs
from .vision import run
from .policy import select
from .plan import jobs

def tasks(source,folder):
    with source.open() as f:
        group=json.loads(next(f))
    picks=select(group['rows'],2)
    if group['group']!='original' or picks!=list(map(tuple,group['picks'])):
        raise ValueError('selection')
    for v,i,s,g in jobs():
        if v!='original':
            break
        for packet,right in picks:
            if i==packet:
                pdf,_=inputs(s,g,folder,v)
                yield i,right,pdf,['full','detail']

if __name__=='__main__':
    model,folder,source,out=map(Path,sys.argv[1:])
    run(model,tasks(source,folder),out)
