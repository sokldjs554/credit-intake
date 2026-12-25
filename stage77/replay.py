"""Use public PDFs for live reproduction. Reference outcomes are not model inputs."""
import argparse
from pathlib import Path
import torch
from stage59.data import packet
from stage67.bench import variant
from stage76.plan import jobs
from .engine import Pool,setup,compare
from audit77 import development


def replay(root):
    torch.set_num_threads(1)
    models=setup(root)
    refs={(r['packet'],r['group']):r for r in development()[0]}
    cases={(8,'jpeg'):(5,1),(6,'original'):(7,0),(6,'jpeg'):(7,0),
           (6,'low'):(7,0),(6,'reordered'):(6,0)}
    with Pool() as pool:
        print('backend',pool.backend)
        for mode,i,s,g in jobs():
            if (i,mode) not in cases:
                continue
            j,target=cases[i,mode]
            pdf=variant(packet(s,g,root/'76'),mode)
            r=compare(pdf,models,pool)
            for k in ('baseline','regions','z','risk','new','context','calls'):
                if refs[i,mode][k]!=r[k]:
                    raise ValueError((i,mode,k))
            before=r['baseline'][j-2]
            after=r['new'][j-2]
            if before['split']==target or after['split']!=target or not after['review'] or after['decision'] is not None:
                raise ValueError('regression')
            print(i,j,mode,before['split'],'->',target,after['reason'],'review',flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path('local'))
    replay(ap.parse_args().root)
