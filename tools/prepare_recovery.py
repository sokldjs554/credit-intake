"""Cache only pixels-derived OCR evidence and frozen image features on former holdout."""
from pathlib import Path
import argparse,hashlib,io,json,subprocess
import numpy as np
import torch
from PIL import Image,ImageFilter,ImageOps
from tools.holdout_forms import ROOT,CONDITIONS,digest,render
from tools.evaluate_holdout import MANIFEST
from tools.check_train import load_backbone,WEIGHTS_SHA
from models.boundary import BoundaryNet
from data.page_dataset import page_tensor

DEST=ROOT/'records/09'


def ink_boxes(image):
    w,h=image.size
    top=round(.88*h)
    gray=np.asarray(image.convert('L'),dtype=np.float32)[top:]
    # Keep faint strokes relative to the local paper level, but reject blank margins.
    mask=gray < np.minimum(231, np.percentile(gray,90,axis=0,keepdims=True)-22)
    mask[mask.mean(axis=1)>.65]=False
    cols=np.flatnonzero(mask.any(axis=0))
    if not len(cols):return []
    gap=max(3,round(w*.036))
    boxes=[]
    for run in np.split(cols,np.flatnonzero(np.diff(cols)>gap)+1):
        x1,x2=int(run[0]),int(run[-1])+1
        rows=np.flatnonzero(mask[:,x1:x2].any(axis=1))
        if x2-x1<w*.04 or x2-x1>w*.5 or len(rows)<4:continue
        pad=max(4,round(h*.015))
        boxes.append((max(0,x1-pad),max(0,top+int(rows[0])-pad),min(w,x2+pad),min(h,top+int(rows[-1])+1+pad)))
    return boxes


def candidates(image,cache):
    records=[]
    for box in ink_boxes(image):
        crop=image.crop(box).convert('L')
        ck=(crop.size,digest(crop))
        if ck not in cache:
            up=crop.resize((crop.width*4,crop.height*4),Image.Resampling.LANCZOS)
            sharp=ImageOps.autocontrast(up.filter(ImageFilter.UnsharpMask(5,180,2)))
            texts=[]
            for im in (up,sharp):
                buf=io.BytesIO()
                im.save(buf,format='PNG')
                p=subprocess.run(['tesseract','stdin','stdout','-l','eng','--psm','7','-c','tessedit_char_whitelist=0123456789/'],
                                 input=buf.getvalue(),capture_output=True,check=True,timeout=25)
                texts.append(p.stdout.decode().strip())
            cache[ck]=texts
        records.append(dict(box=box,raw=cache[ck]))
    return records


@torch.no_grad()
def prepare(path):
    torch.set_num_threads(2)
    model=BoundaryNet().encoder.eval()
    model.load_state_dict(load_backbone(path),strict=True)
    src=ROOT/'records/08'
    data=(src/'manifest.json').read_bytes()
    assert hashlib.sha256(data).hexdigest()==MANIFEST
    manifest=json.loads(data)
    raw=(src/'results.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==json.loads((src/'submission.json').read_text())['result_sha256']
    prior=json.loads(raw)
    cache={}
    pages=sum(manifest['packets'],[])
    record=dict(manifest=MANIFEST,weights=WEIGHTS_SHA,keys=[p['key'] for p in pages],conditions={})
    output=bytearray()
    for condition in CONDITIONS:
        views=[]
        evidence={}
        old=prior['conditions'][condition]
        for p in pages:
            k=p['key']
            im=render(p,condition)
            assert digest(im)==manifest['hashes'][k][condition]
            views.append(page_tensor(im))
            evidence[k]=dict(fixed=old['raw'][k],regions=candidates(im,cache))
        x=torch.stack(views)
        x=(x-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
        features=torch.cat([model(batch) for batch in x.split(8)])
        assert features.shape==(144,512)
        output.extend(features.numpy().astype('<f4').tobytes())
        record['conditions'][condition]=dict(evidence=evidence,rows=old['rows'])
        print(condition,len(cache),flush=True)
    record['feature_sha256']=hashlib.sha256(output).hexdigest()
    DEST.mkdir(exist_ok=True)
    (DEST/'features.f32').write_bytes(output)
    (DEST/'inputs.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--weights',type=Path,default=ROOT/'resnet18-f37072fd.pth')
    prepare(parser.parse_args().weights)
