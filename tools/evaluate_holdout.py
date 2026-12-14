"""Frozen synthetic evaluation. Predictions are made from image features and OCR only."""
import argparse,json,platform,subprocess
from functools import lru_cache
from hashlib import sha256
from statistics import mean
from pathlib import Path

import torch
from models.boundary import BoundaryNet
from models.footer import parse_footer,footer_features
from data.page_dataset import page_tensor
from data.pairs import make_pairs
from evaluation.review import score,select_review
from tools.recheck_footer import train_and_verify
from tools.holdout_forms import ROOT,FOLDER,CONDITIONS,digest,render
from tools.prepare_footer import ocr
from tools.check_train import load_backbone,WEIGHTS_SHA

MANIFEST='d95107532a61bb2c185dde3f2649411ef4e3c65f3e1e615923ce481194e5fc41'
SEEDS=(14,37,83)


def metrics(rows,predictions):
    assert len(rows)==len(predictions)==132
    complete=set(r[0] for r in rows)
    scored=[]
    undecided=0
    for (p,i,a,b,t,k),y in zip(rows,predictions):
        if y is None:
            complete.discard(p)
            undecided+=1
        else:
            scored.append((p,i,k,y))
            if y!=t:complete.discard(p)
    m=score(scored)
    m['exact_packets']=len(complete)
    m['deferred']=undecided
    tp=sum(k!='continue' and y==1 for _,_,k,y in scored)
    denominator=2*tp+m['false_splits']+m['missed_same']+m['missed_cross']
    m['f1']=None if undecided else 2*tp/max(denominator,1)
    return m


def grade(rows,z):
    assert len(z)==132 and torch.isfinite(z).all()
    logits=z.tolist()
    picks=select_review([(r[0],r[1],v) for r,v in zip(rows,logits)])
    assert len(set(picks))==13
    pred=[int(v>=0) for v in logits]
    after=[r[4] if (r[0],r[1]) in picks else y for r,y in zip(rows,pred)]
    return dict(logits=logits,selected=picks,before=metrics(rows,pred),review_simulation=metrics(rows,after))


@torch.no_grad()
def inputs(pages,condition,manifest,encoder):
    images={}
    text={}
    crops={}
    for p in pages:
        k=p['key']
        im=render(p,condition)
        assert digest(im)==manifest['hashes'][k][condition]
        ck=digest(im.crop((250,421,332,459)))
        if ck not in crops:crops[ck]=ocr(im)
        text[k]=crops[ck]
        images[k]=page_tensor(im)
    x=torch.stack(list(images.values()))
    x=(x-torch.tensor([.485,.456,.406])[None,:,None,None])/torch.tensor([.229,.224,.225])[None,:,None,None]
    features=torch.cat([encoder(part) for part in x.split(8)])
    assert features.shape==(144,512)
    return dict(zip(images,features)),text,len(crops)


def evaluate(condition,manifest,heads,encoder):
    groups=manifest['packets']
    pages=[p for g in groups for p in g]
    vectors,text,ncrops=inputs(pages,condition,manifest,encoder)
    rows=[(g[0]['packet'],i,*r) for g in groups for i,r in enumerate(make_pairs(g),2)]
    assert len(rows)==len(set((r[2],r[3]) for r in rows))==132
    x=torch.stack([torch.stack([vectors[r[2]],vectors[r[3]]]) for r in rows])
    hints=torch.tensor([footer_features(text[a],text[b]) for _,_,a,b,_,_ in rows],dtype=torch.float32)
    missing=torch.tensor([footer_features(None,None)]*len(rows),dtype=torch.float32)
    parsed={k:parse_footer(v) for k,v in text.items()}
    rule=[None if parsed[b] is None else int(parsed[b][0]==1) for _,_,_,b,_,_ in rows]
    valid=sum(v is not None for v in parsed.values())
    exact=None if condition=='absent' else sum(parsed[p['key']]==(p['ordinal'],p['total']) for p in pages)
    out=dict(raw=text,unique_crops=ncrops,valid=valid,ocr_exact=exact,rows=rows,
             rule=dict(predictions=rule,metrics=metrics(rows,rule)),runs={},means={})
    for seed in SEEDS:
        runs={}
        for mode in ['single','pair','hybrid','masked']:
            head=heads[seed,mode if mode!='masked' else 'hybrid'].eval()
            with torch.no_grad():
                logits=head(x,missing if mode=='masked' else hints)
            runs[mode]=grade(rows,logits)
        out['runs'][str(seed)]=runs
    for mode in runs:
        out['means'][mode]={}
        for stage in ['before','review_simulation']:
            measures=[m[mode][stage] for m in out['runs'].values()]
            out['means'][mode][stage]={k:mean(m[k] for m in measures) for k in measures[0]}
    pair,hybrid=[out['means'][m]['review_simulation'] for m in ['pair','hybrid']]
    out['passed']=(hybrid['missed_same']<pair['missed_same'] and hybrid['false_splits']<=pair['false_splits']
                   and hybrid['exact_packets']>=pair['exact_packets'])
    return out


def main(path):
    data=(FOLDER/'manifest.json').read_bytes()
    assert sha256(data).hexdigest()==MANIFEST
    manifest=json.loads(data)
    record,heads=train_and_verify()
    torch.set_num_threads(2)
    encoder=BoundaryNet().encoder.eval()
    encoder.load_state_dict(load_backbone(path),strict=True)
    result=dict(manifest_sha256=MANIFEST,weights_sha256=WEIGHTS_SHA,source_sha256=record['source_sha256'],
                torch=str(torch.__version__),python=platform.python_version(),synthetic=True,
                ocr=subprocess.check_output(['tesseract','--version']).decode().splitlines()[0],
                transactions=12,pages=144,rendered_pages=576,seeds=SEEDS,conditions={})
    for condition in CONDITIONS:
        print('Running',condition,flush=True)
        result['conditions'][condition]=evaluate(condition,manifest,heads,encoder)
    result['all_passed']=all(r['passed'] for r in result['conditions'].values())
    (FOLDER/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    for c,r in result['conditions'].items():
        print(c,r['ocr_exact'],r['valid'],r['passed'],r['rule']['metrics'])
        for m,v in r['means'].items():
            print(m,[[round(f[k],3) for k in ('missed_same','missed_cross','false_splits','exact_packets','f1')] for f in v.values()])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--weights',type=Path,default=ROOT/'resnet18-f37072fd.pth')
    main(parser.parse_args().weights)
