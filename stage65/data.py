"""The entire stage 64 benchmark is development data from this point on."""
import json
import sys
from pathlib import Path
import numpy as np
from stage64.data import job_list, read
from stage59.data import packet
from audit64 import spec


def prepare(root):
    folder=root/'features65'
    folder.mkdir(exist_ok=True)
    s=spec()
    for i,g in enumerate(s['packets']):
        pdf=packet(s,g,root/'64')
        images,t,u,_=read(pdf,True)
        np.savez_compressed(folder/f'{i}.npz',images=images,text=t,ocr=u)
        print(i+1,len(images),flush=True)


def packets(root):
    for i,(meta,s,g) in enumerate(job_list()):
        with np.load(root/'features64'/f'{i:03}.npz',allow_pickle=False) as f:
            info,t,u,_=json.loads(f['info'].tobytes())
            if info!=meta:
                raise ValueError("unexpected source")
            yield meta['split'],[s['docs'][k] for k in g],f['images'],t,u
    s=spec()
    for i,g in enumerate(s['packets']):
        with np.load(root/'features65'/f'{i}.npz',allow_pickle=False) as f:
            yield 'train',[s['docs'][k] for k in g],f['images'],f['text'].tolist(),f['ocr'].tolist()


if __name__=='__main__':
    prepare(Path(sys.argv[1]))
