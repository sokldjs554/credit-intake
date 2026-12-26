"""Repeated body typography, form rules, and margins in the rasterized document."""
import sys,json
from pathlib import Path
from importlib import import_module
import numpy as np
import fitz
from stage81.bench import inputs
from stage82.download import prepare

DEVELOPMENT=('117','118','119','120','120b')


def describe(ink):
    rows=ink.sum(1)
    body=np.flatnonzero(rows>=6)
    if not body.size:return [0.]*17
    lo,hi=body[0],body[-1]
    band=ink[lo:lo+40]
    col=band.sum(0)
    occupied=np.flatnonzero(col>=1)
    top=ink[lo:lo+17]
    mid=ink[130:380]
    return [lo,hi,float(ink.mean()),float((rows>175).sum()),float((ink.sum(0)>100).sum()),
            float((rows>8).sum()),float((rows>20).sum()),occupied[0],occupied[-1],
            float(col.max()),float(top.sum()),float(top[:,:54].sum()),float(top[:,-54:].sum()),
            float(top[:,85:171].sum()),float(band.sum()),float(mid.sum()),float(ink[400:].sum())]


def page_features(pdf):
    with fitz.open(stream=pdf,filetype='pdf') as doc:
        data=[]
        for p in doc:
            pix=p.get_pixmap(matrix=fitz.Matrix(256/p.rect.width,512/p.rect.height),colorspace=fitz.csGRAY)
            x=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)
            data.append(describe(x[:512,:256]<195))
    return np.asarray(data,dtype=float).round(5).tolist()


def collect(root,dest,name):
    spec=import_module('stage'+name+'.plan')
    prepare(root/name,spec.spec())
    with (dest/('layout'+name+'.jsonl')).open('x') as f:
        for v,i,s,g in spec.jobs():
            pdf,_=inputs(s,g,root/name,v)
            print(json.dumps(dict(group=v,packet=i,features=page_features(pdf))),file=f,flush=True)


if __name__=='__main__':
    root,dest=map(Path,sys.argv[1:3])
    dest.mkdir(parents=True,exist_ok=True)
    for name in (*DEVELOPMENT,'121'):
        collect(root,dest,name)
