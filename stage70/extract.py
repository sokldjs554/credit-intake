"""Coarse visual statistics only, identical thumbnail path for training and inference."""
from pathlib import Path
import sys,json
import fitz
from PIL import Image
import numpy as np
from stage59.data import packet
from stage67.bench import variant
from stage67.plan import spec as first
from stage68.plan import spec as second
from stage68b.plan import spec as third
from stage69.plan import spec as dev

def descriptor(image):
    if image.shape!=(80,64):
        raise ValueError('invalid thumbnail')
    x=1-image.astype(float)/255
    rows=x.mean(axis=1)
    active=rows>.013
    y=int(active.argmax())
    band=x[y:y+5]
    return [round(float(v),5) for v in (
        y/80, (79-active[::-1].argmax())/80, band[:,19:45].mean(),band[:,:15].mean(),
        band[:,49:].mean(),(band.max(0)>.05).mean(),rows[:18].max(),rows[60:].max(),
        (rows[:18]>.16).mean(),(rows>.18).mean(),(rows<.012).mean(),
        x[:20].mean(),x[20:60].mean(),x[60:].mean(),
        x[50:,32:].mean()-x[50:,:32].mean(),x[5:21,25:39].mean())]

def describe(pdf):
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        features=[]
        for page in doc:
            scale=min(288/page.rect.width,400/page.rect.height)
            pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),colorspace=fitz.csGRAY)
            im=Image.frombytes('L',(pix.width,pix.height),pix.samples)
            features.append(descriptor(np.asarray(im.resize((64,80),Image.Resampling.BOX))))
        return features

def run(root,out):
    with out.open('x') as f:
        for name,s in [('67',first()),('68',second()),('68b',third()),('69',dev())]:
            for i,g in enumerate(s['packets'],1):
                pdf=packet(s,g,root/name)
                for v in ('original','jpeg','low','skew'):
                    x=describe(variant(pdf,v))
                    print(json.dumps([name,i,v,x],separators=(',',':')),file=f,flush=True)
                print(name,i,flush=True)

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
