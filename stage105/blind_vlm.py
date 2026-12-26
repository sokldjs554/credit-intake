"""One pair at each end of an original packet, irrespective of predictions."""
from pathlib import Path
import sys
from stage81.bench import inputs
from .plan import jobs
from .vision import run

def tasks(folder):
    import fitz
    for v,i,s,g in jobs():
        if v!='original':
            break
        pdf,_=inputs(s,g,folder,v)
        with fitz.open(stream=pdf,filetype='pdf') as doc:
            for p in sorted({2,len(doc)}):
                yield i,p,pdf,None

if __name__=='__main__':
    model,cache,out=map(Path,sys.argv[1:])
    run(model,tasks(cache),out)
