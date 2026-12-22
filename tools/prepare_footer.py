"""Reproduce the stage 7 development inputs offline from the original fixtures and weights."""
from pathlib import Path
import argparse, hashlib, io, json, subprocess
import torch
import torchvision
from PIL import Image
from tools.recheck_dataset import image_payload
from tools.check_dataset import unpack
from tools.check_train import load_backbone, WEIGHTS_SHA
from tools.checks import fixtures
from data.page_dataset import page_tensor
from data.pairs import make_pairs, check_split
from data.sampling import unique_train
from models.boundary import BoundaryNet

ROOT=Path(__file__).resolve().parents[1]


def ocr(image, *, single_thread=False):
    import os
    crop=image.crop((250,421,332,459)).convert('L').resize((328,152),Image.Resampling.LANCZOS)
    data=io.BytesIO()
    crop.save(data,format='PNG')
    p=subprocess.run(['tesseract','stdin','stdout','-l','eng','--psm','7','-c','tessedit_char_whitelist=0123456789/'],
                     input=data.getvalue(),capture_output=True,check=True,timeout=20,
                     env=dict(os.environ,OMP_THREAD_LIMIT='1') if single_thread else None)
    return p.stdout.decode().strip()


def prepare(path):
    torch.set_num_threads(2)
    folder=ROOT/'records/07'
    folder.mkdir(exist_ok=True)
    images=unpack(*image_payload())
    groups=fixtures()
    ids=lambda gs:[p['doc'] for g in gs for p in g]
    check_split(ids(groups[:6]),ids(groups[6:]))
    truth={}
    for g in groups:
        for i,p in enumerate(g):
            pages=[q['pos'] for q in g if q['doc']==p['doc']]
            key=p['key']
            t=[pages.index(p['pos'])+1,len(pages)]
            assert truth.setdefault(key,t)==t
    train=unique_train([p for g in groups[:6] for p in make_pairs(g)])
    dev=[(f'P{i:02}',j,*row) for i,g in enumerate(groups[6:],1) for j,row in enumerate(make_pairs(g),2)]
    a={k for row in train for k in row[:2]}
    b={k for row in dev for k in row[2:4]}
    pixels=lambda keys:{hashlib.sha256(images[k].tobytes()).hexdigest() for k in keys}
    assert not (a & b or pixels(a)&pixels(b)) and len(train)==22 and len(dev)==65
    text={k:ocr(im) for k,im in images.items()}
    model=BoundaryNet().encoder.eval()
    model.load_state_dict(load_backbone(path),strict=True)
    stack=torch.stack([page_tensor(im) for im in images.values()])
    x=(stack-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
    with torch.no_grad():
        features=torch.cat([model(batch) for batch in x.split(8)]).numpy().astype('<f4')
    assert features.shape==(32,512)
    buf=features.tobytes()
    (folder/'features.f32').write_bytes(buf)
    record=dict(keys=list(images),raw=text,truth=truth,train=train,dev=dev,feature_sha256=hashlib.sha256(buf).hexdigest(),
                weights_sha256=WEIGHTS_SHA,torch=str(torch.__version__),torchvision=str(torchvision.__version__),
                ocr_engine=subprocess.check_output(['tesseract','--version']).decode().splitlines()[0],
                split={'train':sorted(a),'development':sorted(b)})
    (folder/'inputs.json').write_text(json.dumps(record,indent=2)+'\n')
    print(list(text.values()))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--weights',type=Path,default=ROOT/'resnet18-f37072fd.pth')
    prepare(parser.parse_args().weights)
