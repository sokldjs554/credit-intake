"""Create one unlabelled example, preserving any existing personal file."""
import argparse,importlib
from pathlib import Path
from stage81.manual import save
from stage81.bench import inputs
from stage82.download import ensure

def prepare(root,stage,i,condition):
    plan=importlib.import_module('stage'+stage+'.plan').spec()
    if not 1<=i<=len(plan['packets']):
        raise ValueError('packet out of range')
    g=plan['packets'][i-1]
    if condition=='reordered':
        g=g[1:]+g[:1]
    k=plan['docs'][g[0]]['source']
    ensure(root/stage,k,plan['sources'][k])
    pdf,notice=inputs(plan,g,root/stage,condition)
    base=root/f'forms-{stage}-{i}-{condition}'
    save(base.with_suffix('.pdf'),pdf)
    if notice:
        save(base.with_suffix('.notice.pdf'),notice)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['82b','86','86b','86c'])
    p.add_argument('packet',type=int)
    p.add_argument('condition',choices=['original','reordered','jpeg','low','skew'])
    p.add_argument('--root',type=Path,default=Path('local'))
    a=p.parse_args()
    prepare(a.root,a.stage,a.packet,a.condition)
