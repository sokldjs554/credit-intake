"""Inspect original cell pixels and active projections without a web service."""
from pathlib import Path
import json,base64,sys
import numpy as np
from io import BytesIO
from PIL import Image
from tools.review_trial import OUT,ROOT,draw,digest
from extract.amount_review import ink_runs,small_marks

def overlay(gray):
    ink=gray<200
    bounds=[]
    for l,r in ink_runs(gray):
        ys=np.flatnonzero(ink[:,l:r].any(axis=1))
        bounds.append([l,int(ys[0]),r,int(ys[-1])+1])
    if not bounds:return []
    top=min(b[1] for b in bounds)
    h=max(b[3] for b in bounds)-top
    boxes=[[l,t,r,b,b-t<=.45*h and t>=top+.5*h] for l,t,r,b in bounds]
    assert sum(b[-1] for b in boxes)==small_marks(gray)
    return boxes

def build(path):
    data=json.loads((OUT/'results.json').read_text())
    docs=json.loads((OUT/'manifest.json').read_text())['items']
    prior=json.loads((OUT.parent/'submission.json').read_text())['results']['regression']['rows']
    old=json.loads((OUT.parent/'cells.json').read_text())['regression']
    result={}
    for r in [t for t in prior if t['key']=='K11']+data['rows']:
        key,mode=r['key'],r['condition']
        if key=='K11':
            png=next(t['cells'][0]['png'] for t in old if t['key']==key and t['condition']==mode)
            im=Image.open(BytesIO(base64.b64decode(png)))
            text='71,11 원'
        else:
            doc=next(d for d in docs if d['key']==key)
            im=draw(doc,mode).convert('L')
            assert digest(im)==doc['hashes'][mode]
            text=doc['text']
        gray=np.array(im)
        assert r['evidence'][0]['marks']==small_marks(gray)
        boxes=overlay(gray)
        if boxes:
            left=max(0,boxes[0][0]-10)
            right=min(im.width,boxes[-1][2]+10)
            im=im.crop((left,0,right,im.height))
            boxes=[[l-left,t,b-left,y,mark] for l,t,b,y,mark in boxes]
        buf=BytesIO()
        im.save(buf,'PNG')
        result.setdefault(key,{})[mode]=dict(row=r,img=base64.b64encode(buf.getvalue()).decode(),box=boxes,w=im.width,h=im.height,text=text)
    html=(ROOT/'templates/review_report.html').read_text()
    path.write_text(html.replace('__DATA__',json.dumps(result,ensure_ascii=False).replace('</','<\\/')))

if __name__=='__main__':
    build(Path(sys.argv[1]))
