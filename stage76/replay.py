"""Actual CPU OCR on former failures. Answers enter only after inference."""
import argparse
from pathlib import Path
import torch
from stage59.data import packet
from stage67.bench import variant
from stage74.plan import spec as earlier
from stage75.plan import spec as previous
from .engine import Pool,setup,compare
from audit76 import development


def replay(root):
    torch.set_num_threads(1)
    models=setup(root)
    refs={(r['packet'],r['group']):r for r in development()[0]}
    with Pool() as pool:
        print('backend',pool.backend)
        for tag,plan,i,j,views in [('74',earlier(),1,11,['skew']),('74',earlier(),2,5,['skew']),
                                  ('75',previous(),5,4,['jpeg','low','skew'])]:
            pdf=packet(plan,plan['packets'][i-1],root/tag)
            for mode in views:
                r=compare(variant(pdf,mode),models,pool)
                if tag=='75':
                    for k in ('old','regions','z','risk','new','fast_only','calls'):
                        if refs[i,mode][k]!=r[k]:
                            raise ValueError((tag,i,mode,k))
                after=r['new'][j-2]
                before=r['fast_only' if tag=='75' else 'old'][j-2]
                if before['split'] or not after['split'] or not after['review'] or after['decision'] is not None:
                    raise ValueError('regression')
                print(tag,i,j,mode,'0 -> 1',after['reason'],'review',flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path('local'))
    replay(ap.parse_args().root)
