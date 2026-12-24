"""Replay failures from original PDF bytes. Results are compared only after inference."""
import argparse
from pathlib import Path
import torch
from stage59.data import packet
from stage67.bench import variant
from stage73.engine import compare as baseline
from stage73.plan import spec
from .engine import compare,setup
from audit74 import R,old,rows

def replay(root):
    torch.set_num_threads(1)
    models=setup(root)
    s=spec()
    outputs=[{(x['group'],x['packet']):x for x in rows(p)}
             for p in [old/'output.jsonl',R/'dev.jsonl']]
    for i,mode,pages in [(2,'skew',[5,6,7]),(2,'jpeg',[6]),(3,'low',[7]),
                         (6,'original',[4]),(6,'skew',[4])]:
        pdf=variant(packet(s,s['packets'][i-1],root/'73'),mode)
        before,after=baseline(pdf,models),compare(pdf,models)
        for saved,actual in zip(outputs,[before,after],strict=True):
            for key in ('new','routes','calls','evidence','z'):
                if saved[mode,i][key]!=actual[key]:
                    raise ValueError((i,mode,key))
        for page in pages:
            a,b=before['new'][page-2],after['new'][page-2]
            if a['split']==b['split'] or b['decision'] is not None:
                raise ValueError('no reviewed change')
            print(i,mode,page,a['split'],'->',b['split'],b['reason'],flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path('local'))
    replay(ap.parse_args().root)
