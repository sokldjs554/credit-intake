"""Cache only numeric features for fitting and development. Publisher PDFs stay local."""
import json,sys
from pathlib import Path
from stage59.data import packet
from stage67.bench import variant
from .features import geometry,pages
from stage67.plan import spec as a
from stage68.plan import spec as b
from stage68b.plan import spec as c

def run(root,out):
    with out.open('x') as f:
        for stage,s in [('67',a()),('68',b()),('68b',c())]:
            for i,g in enumerate(s['packets'],1):
                pdf=packet(s,g,root/stage)
                for v in ('original','jpeg'):
                    p=pages(variant(pdf,v))
                    print(json.dumps([stage,i,v,geometry(p)],separators=(',',':')),file=f,flush=True)
                    if v=='original' and len(g)>1:
                        n=s['docs'][g[0]]['pages']
                        print(json.dumps([stage,i,'reordered',geometry(p[n:]+p[:n])],separators=(',',':')),file=f,flush=True)
                print(stage,i,flush=True)
if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
