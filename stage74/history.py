"""Run historical sentinel cases in isolation, independently of test scoring."""
import argparse
from pathlib import Path
import torch
from stage59.data import packet
from stage67.bench import variant
from stage71c.plan import spec as early
from stage72.plan import spec as later
from stage72b.plan import spec as recent
from .engine import compare,setup

def replay(root):
    torch.set_num_threads(1)
    models=setup(root)
    for tag,spec,i,pages,conditions in [
        ('72b',recent,1,[5],('original','jpeg','low','skew')),
        ('72',later,1,[2],('skew',)),('71c',early,1,[],('original',)),
        ('71c',early,10,[4,5,6],('skew',))]:
        s=spec()
        g=s['packets'][i-1]
        source=packet(s,g,root/tag)
        for v in conditions:
            out=compare(variant(source,v),models)
            truth=sum(([1]+[0]*(s['docs'][k]['pages']-1) for k in g),[])[1:]
            for j in pages or range(2,len(truth)+2):
                item=out['new'][j-2]
                if item['split']!=truth[j-2] or item['decision'] is not None:
                    raise ValueError((tag,v,i,j))
                print(tag,v,i,j,truth[j-2],item['split'],item['review'],flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=Path('local'))
    replay(parser.parse_args().root)
