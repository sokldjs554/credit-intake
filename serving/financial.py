"""Read-only checks on a manually selected consolidated income statement page."""
import re
import subprocess
from io import BytesIO
from functools import lru_cache
import numpy as np
import torch
from PIL import Image, ImageOps
from models.finance_cells import FIELDS, encode, network


def patches(data, page):
    import pymupdf as pdf
    with pdf.open(stream=data, filetype='pdf') as doc:
        if not 1 <= page <= len(doc):
            raise ValueError('page out of range')
        pg = doc[page-1]
        if not (820 < pg.rect.width < 860 and 580 < pg.rect.height < 610):
            raise ValueError('only landscape A4 financial tables')
        img = pg.get_pixmap(matrix=pdf.Matrix(2.8,2.8),clip=pdf.Rect(0,60,402,274),alpha=False)
        gray = np.frombuffer(img.samples,np.uint8).reshape(img.height,img.width,3)[:,:,0].copy()
    gray[gray>185]=255
    gray[(gray[:,:342]<175).sum(1)>220,:] = 255
    return gray


def segments(mask,gap):
    indices = np.flatnonzero(mask)
    if indices.size:
        for run in np.split(indices, np.where(np.diff(indices)>gap+1)[0]+1):
            yield int(run[0]), int(run[-1]+1)


def propose(gray):
    labels = gray[:,48:348]
    for a,b in segments((labels<160).sum(1)>=3,4):
        if not 12 <= b-a <= 38:
            continue
        cy = (a+b)//2
        band = gray[cy-19:cy+20,358:660] if cy>=19 else None
        if band is None:
            continue
        for left,right in segments((band<160).any(0),10):
            if right-left<23:
                continue
            if right-left<=120 and (left+right)/2<=210:
                yield (358+left,cy-19,358+right,cy+20), labels[a:b], band[:,left:right]
            # An ambiguous leading cell must never fall through to the prior year.
            break


def parse_amount(s):
    if not re.fullmatch(r'(?:0|[1-9]\d{0,2}(?:,\d{3})*|[1-9]\d{3,5})',s,flags=re.ASCII):
        return None
    return int(s.replace(',',''))


@lru_cache(maxsize=256)
def ocr_png(data):
    proc = subprocess.run(['tesseract','stdin','stdout','-l','eng','--psm','7','-c',
                           'tessedit_char_whitelist=0123456789,'],input=data,capture_output=True,
                          check=True,timeout=10)
    return proc.stdout.decode().strip()


def read_number(crop):
    img = ImageOps.autocontrast(Image.fromarray(crop))
    img = img.resize((img.width*3,img.height*3),Image.Resampling.LANCZOS)
    buf = BytesIO()
    ImageOps.expand(img,border=20,fill=255).save(buf,format='PNG')
    return ocr_png(buf.getvalue())


def load(weights,task,phase):
    model = network(task)
    model.load_state_dict(torch.load(weights/f'{task}-{phase}.pt',weights_only=True,map_location='cpu'))
    return model.eval()


def resolve(rows):
    fields = {}
    for key in FIELDS[1:]:
        choices = [r for r in rows if r['label']==key and r['kie']>=.65 and r['layout']>=.6]
        if len(choices)!=1:
            reason = 'ambiguous' if choices else 'no_confident_row'
            fields[key] = dict(value=None,reason=reason)
        else:
            r = choices[0]
            value = parse_amount(r['raw'])
            fields[key] = dict(value=value,box=r['box'],reason='review_only' if value is not None else 'invalid_ocr')
    return fields


@torch.inference_mode()
def extract(gray, layout, kie):
    rows = []
    for box,label,num in propose(gray):
        prob = layout(torch.from_numpy(encode(num))[None]).softmax(1)[0,1].item()
        scores = kie(torch.from_numpy(encode(label))[None]).softmax(1)[0]
        rows.append(dict(box=list(box),label=FIELDS[int(scores.argmax())],layout=round(prob,5),
                         kie=round(float(scores.max()),5),raw=read_number(num) if prob>=.6 else ''))
    return dict(eligible_for_registration=False,rows=rows,fields=resolve(rows))
