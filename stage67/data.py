"""Chronology: train through 66A. Use 66B for policy development only."""
from pathlib import Path
import sys
import numpy as np
from stage59.data import packet
from stage64.data import read
from stage65.data import packets
from stage65.plan import spec as s65
from stage66.plan import spec as s66
from stage66b.plan import spec as s66b


def additional(root, write=False):
    folder=root/'features67'
    folder.mkdir(exist_ok=True)
    for step,plan in [('65',s65),('66',s66),('66b',s66b)]:
        s=plan()
        for i,g in enumerate(s['packets']):
            file=folder/f'{step}-{i}.npz'
            if write and not file.exists():
                pdf=packet(s,g,root/step)
                images,text,other,_=read(pdf,True)
                np.savez_compressed(file,images=images,text=text,other=other)
            with np.load(file,allow_pickle=False) as f:
                yield 'dev' if step=='66b' else 'train',[s['docs'][k] for k in g],f['images'],f['text'].tolist(),f['other'].tolist()


def corpus(root):
    yield from packets(root)
    yield from additional(root)


if __name__=='__main__':
    for i,r in enumerate(additional(Path(sys.argv[1]),True)):
        print(i,r[0],len(r[2]),flush=True)
