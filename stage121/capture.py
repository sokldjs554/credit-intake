"""Cache all original page pairs using the unchanged two-prompt baseline."""
import sys
from pathlib import Path
from stage120 import cache_vlm
from stage115.vision import render
from stage81.bench import inputs
from . import plan


def pairs(folder,spec,parity):
    import fitz
    for v,i,s,g in spec.jobs():
        if v!='original':break
        pdf,_=inputs(s,g,folder,v)
        with fitz.open(stream=pdf,filetype='pdf') as doc:
            for j in range(2,len(doc)+1):
                if j%2==parity:
                    yield i,j,*render(doc,j)


def collect(model,cache,dest,parity):
    original=cache_vlm.cases
    try:
        cache_vlm.cases=lambda d,s:pairs(d,s,parity)
        cache_vlm.extract(model,cache,dest/str(parity),['121'])
    finally:
        cache_vlm.cases=original


if __name__=='__main__':
    collect(*map(Path,sys.argv[1:4]),int(sys.argv[4]))
