"""Evaluation-only. Reads external originals locally. No document pixels or OCR text in output."""
import argparse
from collections import defaultdict
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tarfile
import urllib.request
from time import perf_counter
from PIL import Image, ImageOps
import pypdfium2 as pdfium

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'records/22'
SOURCES=['f13614ck','p1ko','f1040','f1040s1','f941','fw9','f1120','f1065']
TYPES=['budget','email','form']
PROMPTS=['a financial budget document with tables of costs and expenses',
         'an email message with a sender, recipient and subject line',
         'a form with blank fields to fill out and checkboxes']
CLIP_FILES=['config.json','preprocessor_config.json','tokenizer_config.json','tokenizer.json',
            'special_tokens_map.json','vocab.json','merges.txt','pytorch_model.bin']


def sha(data):
    return sha256(data).hexdigest()


def download(folder):
    (folder/'clip').mkdir(exist_ok=True,parents=True)
    urls=[('part1','https://huggingface.co/datasets/jordyvl/rvl_cdip_n_mp/resolve/main/data.tar.gz')]
    urls += [(n,f'https://www.irs.gov/pub/irs-pdf/{n}.pdf') for n in SOURCES]
    urls += [('clip/'+n,'https://huggingface.co/openai/clip-vit-base-patch32/resolve/main/'+n) for n in CLIP_FILES]
    for n,u in urls:
        path=folder/n
        if path.exists():
            continue
        req=urllib.request.Request(u,headers={'Range':'bytes=0-50331647'} if n=='part1' else {})
        with urllib.request.urlopen(req,timeout=180) as stream:
            path.write_bytes(stream.read(50331648 if n=='part1' else -1))


def render(data):
    with closing(pdfium.PdfDocument(data)) as pdf:
        if not 1<=len(pdf)<=20:
            raise ValueError('page limit')
        pages=[]
        for i in range(len(pdf)):
            with closing(pdf[i]) as pg:
                w,h=pg.get_size()
                with closing(pg.render(scale=min(672/w,940/h))) as bmp:
                    im=bmp.to_pil().convert('RGB').copy()
                    pages.append(ImageOps.pad(im,(336,470),method=Image.Resampling.LANCZOS,color='white'))
        return pages


def sources(folder):
    archive=folder/'part1'
    assert sha(archive.read_bytes())=='1e2fd1c6782ed30384dfadedb55089b69e7a3513731581e1f088a74641a908a0'
    cand=defaultdict(list)
    try:
        with tarfile.open(archive,'r|gz') as tar:
            for i,m in enumerate(tar):
                if not m.isfile() or not m.name.lower().endswith('.pdf') or i<16:
                    continue
                k=m.name.split('/')[-2]
                if k not in TYPES:
                    continue
                data=tar.extractfile(m).read()
                try:
                    with closing(pdfium.PdfDocument(data)) as pdf:
                        if 2<=len(pdf)<=6:
                            cand[k].append((sha(data),data))
                except pdfium.PdfiumError:
                    continue
    except (tarfile.ReadError,EOFError):
        pass
    material={}
    seen=set()
    for k in TYPES:
        chosen=0
        for digest,data in sorted(cand[k]):
            try:
                ims=render(data)
            except (pdfium.PdfiumError,ValueError):
                continue
            ids={sha(im.tobytes()) for im in ims}
            if ids&seen or len(ids)!=len(ims):
                continue
            seen.update(ids)
            chosen+=1
            material[k[0]+str(chosen)]=(k,digest,ims)
            if chosen==9:
                break
        if chosen!=9:raise ValueError((k,chosen))
    for n in SOURCES:
        data=(folder/n).read_bytes()
        material[n]=('irs',sha(data),render(data))
    return material


def plan(folder,docs):
    groups=[['b1','b2','b3'],['e1','e2','e3'],['f1','f2','f3']]
    groups += [[k+str(i) for k in 'bef'] for i in range(4,10)]
    groups += [SOURCES[:2],SOURCES[2:5],SOURCES[5:]]
    used=[k for g in groups for k in g]
    assert len(set(used))==len(used)==len(docs)
    assert all(sum(len(docs[k][2]) for k in g)<=20 for g in groups)
    models={n:sha((folder/'clip'/n).read_bytes()) for n in CLIP_FILES}
    assert models['pytorch_model.bin']=='a63082132ba4f97a80bea76823f544493bffa8082296d62d71581a4feff1576f'
    return dict(groups=groups,docs={k:dict(kind=t,digest=h,n=len(p)) for k,(t,h,p) in docs.items()},
                clip=models,types=TYPES,prompts=PROMPTS,script=sha(Path(__file__).read_bytes()),
                protocol=sha((ROOT/'docs/field-protocol.md').read_bytes()))


def metrics(truth,pred):
    tp=sum(a and b for a,b in zip(truth,pred,strict=True))
    return dict(tp=tp,fp=sum(pred)-tp,fn=sum(truth)-tp,tn=len(pred)-sum(pred)-sum(truth)+tp)


def run(folder,cache,docs,spec):
    import torch
    from transformers import CLIPImageProcessor,CLIPModel,CLIPTokenizerFast
    from tools.check_quant import cpu_session
    from tools.demo_split import make_pdf
    from serving.split_pdf import split_pdf
    from tools.recheck_packet import normalized
    torch.set_num_threads(2)
    path=folder/'clip'
    model=CLIPModel.from_pretrained(path,local_files_only=True).eval()
    tok=CLIPTokenizerFast.from_pretrained(path,local_files_only=True)
    prep=CLIPImageProcessor.from_pretrained(path,local_files_only=True)
    tokens=tok(PROMPTS,padding=True,return_tensors='pt')
    graph=cache/'packet11-int8.onnx'
    assert sha(graph.read_bytes())==json.loads((ROOT/'records/11/split.json').read_text())['model_sha256']
    session=cpu_session(graph)
    rows=[]
    for idx,group in enumerate(spec['groups']):
        ims=[im for k in group for im in docs[k][2]]
        keys=[k for k in group for _ in docs[k][2]]
        truth=[int(a!=b) for a,b in zip(keys,keys[1:])]
        pdf=make_pdf(ims)
        tic=perf_counter()
        split,parts=split_pdf(pdf,session)
        elapsed=round(1000*(perf_counter()-tic),2)
        starts=[int(x>=0) for x in split['logits']]
        row=dict(group=group,subset='same' if idx<3 else 'mixed' if idx<9 else 'irs',
                 pages=len(ims),truth=truth,int8=starts,int8_score=metrics(truth,starts),
                 gate=split['status'],ms=elapsed,parts=len(parts))
        if idx<9:
            tic=perf_counter()
            with torch.inference_mode():
                scores=model(**tokens,**prep(images=ims,return_tensors='pt')).logits_per_image
            pred=scores.argmax(1).tolist()
            changes=[int(a!=b) for a,b in zip(pred,pred[1:])]
            labels=[TYPES.index(docs[k][0]) for k in keys]
            row.update(clip_ms=round(1000*(perf_counter()-tic),2),clip_pred=pred,labels=labels,
                       clip=changes,clip_score=metrics(truth,changes),
                       first_correct=sum(int(a==b and (i==0 or truth[i-1])) for i,(a,b) in enumerate(zip(pred,labels))))
        rows.append(row)
        print(idx,row['int8_score'],row.get('clip_score'),flush=True)
    return dict(rows=rows,manifest=sha((OUT/'field-manifest.json').read_bytes()))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('external',type=Path)
    p.add_argument('cache',type=Path)
    p.add_argument('--fetch',action='store_true')
    p.add_argument('--freeze',action='store_true')
    p.add_argument('--out',type=Path,default=OUT/'field-results.json')
    a=p.parse_args()
    if a.fetch:download(a.external)
    docs=sources(a.external)
    spec=plan(a.external,docs)
    if a.freeze:
        with (OUT/'field-manifest.json').open('x') as f:json.dump(spec,f,indent=2)
    else:
        assert json.loads((OUT/'field-manifest.json').read_text())==spec
        a.out.write_text(json.dumps(run(a.external,a.cache,docs,spec),indent=2)+'\n')
