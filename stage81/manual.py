"""Create the two unlabelled inputs locally without clobbering a user file."""
from stage80.manual import fingerprint
from pathlib import Path
import argparse

def save(path,data):
    if path.exists():
        if fingerprint(path.read_bytes())!=fingerprint(data):
            raise ValueError('different file already present')
    else:
        with path.open('xb') as f:
            f.write(data)
    print(path)

def prepare(root,stage,packet,condition):
    from stage81.bench import inputs
    from stage81.plan import spec as main
    from stage80b.plan import spec as dev
    from stage81b.plan import spec as extra
    from stage81c.plan import spec as final
    s={'80b':dev,'81':main,'81b':extra,'81c':final}[stage]()
    if not 1<=packet<=len(s['packets']):
        raise ValueError('invalid packet number')
    data,notice=inputs(s,s['packets'][packet-1],root/stage,condition)
    base=root/f'forms-{stage}-{packet}-{condition}'
    save(base.with_suffix('.pdf'),data)
    if notice:
        save(base.with_suffix('.notice.pdf'),notice)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=['80b','81','81b','81c'])
    p.add_argument('packet',type=int)
    p.add_argument('condition',choices=['original','jpeg','low','skew'])
    p.add_argument('--root',type=Path,default=Path('local'))
    a=p.parse_args()
    prepare(a.root,a.stage,a.packet,a.condition)
