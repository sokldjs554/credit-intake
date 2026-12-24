"""Read headings from local development packets only. Never distribute this cache."""
import json,sys
from pathlib import Path
from stage59.data import packet
from stage67.bench import variant
from stage64.data import read
from stage69.plan import spec as previous
from stage70.plan import spec as last

def run(root,out):
    with out.open('x') as f:
        for tag,s in [('69',previous()),('70',last())]:
            cache={}
            for v in ['original','jpeg','low','skew']:
                for i,g in enumerate(s['packets'],1):
                    if i not in cache:
                        cache[i]=packet(s,g,root/tag)
                    _,text,_,_=read(variant(cache[i],v))
                    print(json.dumps([tag,i,v,[t[:160] for t in text]],ensure_ascii=False),file=f,flush=True)
                    print(tag,v,i,flush=True)

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
