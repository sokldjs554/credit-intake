"""Separate review experiment: never copy a predicted number without visible evidence."""
from decimal import Decimal
from pathlib import Path
from time import perf_counter
import argparse
import hashlib
import json

from PIL import Image, ImageDraw, ImageOps
import fitz
from serving.domestic import FIELDS,locate,number,ocr,center
from .reader import Reader,ROOT

def agree(vlm,visible,native):
    if visible is None or native is None:
        return None,'missing_evidence'
    if Decimal(visible)!=Decimal(native):
        return None,'source_conflict'
    if vlm is None:
        return None,'model_hold'
    if Decimal(visible)!=Decimal(vlm):
        return None,'model_conflict'
    return vlm,'agreement_review_only'

def corroborate(image,record):
    if 'box' not in record:
        return None
    box=record['box']
    x,y=center(box)
    dx=(box[2]-box[0])/2+1.5
    coords=(x-dx,y-6,x+dx,y+8)
    patch=image.crop(tuple(round(c*5) for c in coords)).getchannel('R')
    return number(ocr(ImageOps.expand(ImageOps.autocontrast(patch),border=20,fill=255),True))

def check(model,page,period,hide=False):
    start=perf_counter()
    # Static PDF text supplies candidate geometry only. Mask before BOTH image readers.
    labels=FIELDS['group']
    records=locate(page.get_text('words'),labels,period)
    pix=page.get_pixmap(matrix=fitz.Matrix(5,5),colorspace=fitz.csRGB)
    image=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
    if hide:
        ImageDraw.Draw(image).rectangle((600,0,image.width,image.height), fill='white')
    table=image.crop((0,450,1925,1080)).resize((532,168), Image.Resampling.LANCZOS)
    prediction=model.read(table,'group')
    parts=prediction['raw'].replace('|',' ').split()
    candidates=[number(p) for p in parts] if len(parts)==3 else [None]*3
    fields=[]
    for field,value in zip(labels,candidates,strict=True):
        r=records[field]
        visual=corroborate(image,r)
        native=r.get('native')
        accepted,reason=agree(value,visual,native)
        source=visual if visual is not None and native is not None and Decimal(visual)==Decimal(native) else None
        fields.append(dict(field=field,box=r.get('box'),visible=visual,source=source,model=value,
                           guarded=accepted,reason=r.get('reason') if 'box' not in r else reason))
    return dict(prediction=prediction,fields=fields,registration=False,check_ms=round(1000*(perf_counter()-start),1))

def run(args):
    import torch
    torch.set_num_threads(3)
    reader=Reader(args.model)
    spec=json.loads((ROOT/'records/25/statements.json').read_text())
    with args.output.open('x',encoding='utf8') as f:
        for r in spec:
            if r['scope']!='group':
                continue
            k=r['key']
            pdf=(args.folder/k).read_bytes()
            if hashlib.sha256(pdf).hexdigest()!=r['sha256']:
                raise ValueError('source mismatch')
            with fitz.open(stream=pdf,filetype='pdf') as doc:
                for hide in ([False,True] if k in ('w0','w4','w6','w8') else [False]):
                    answer=check(reader,doc[r['page']-1],r['period'],hide)
                    print(json.dumps(dict(answer,key=k,masked=hide),ensure_ascii=False),file=f,flush=True)
                    print(k,hide,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('folder','model','output'):
        p.add_argument('--'+k,type=Path,required=True)
    run(p.parse_args())
