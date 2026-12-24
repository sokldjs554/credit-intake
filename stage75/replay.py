"""Re-run the two development misses on the original public PDFs."""
import argparse
from pathlib import Path
import torch
from stage59.data import packet
from stage67.bench import variant
from stage74.plan import spec
from .engine import setup, compare
from audit75 import development


def replay(root):
    torch.set_num_threads(1)
    bundle=setup(root)
    plan=spec()
    refs={(r['packet'],r['group']): r for r in development()[0]}
    for i,right in [(1,11),(2,5)]:
        pdf=packet(plan,plan['packets'][i-1],root/'74')
        for mode in ('skew','low'):
            actual=compare(variant(pdf,mode),bundle)
            for key in ('z','old','new','regions','risk','calls','evidence'):
                if actual[key]!=refs[i,mode][key]:
                    raise ValueError((i,mode,key))
            before,after=(actual[k][right-2] for k in ('old','new'))
            if mode=='skew' and (before['split'] or not after['split'] or after['decision'] is not None):
                raise ValueError('review regression')
            print(i,mode,right,actual['regions'][right-1]['code'],before['split'],
                  '->',after['split'],after['reason'],flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path('local'))
    replay(ap.parse_args().root)
