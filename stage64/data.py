"""Historical PDF extraction. Only thumbnails, header/footer text stay in the local cache."""
import re
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import fitz
import numpy as np
from PIL import Image
from stage52.data import merge, sha, render
from stage52.read import ocr
from stage58.data import assemble
from stage62.policy import normalize

ROOT = Path(__file__).resolve().parents[1] / 'records'
SOURCES = ('52/plan 52/second 53/plan 53/hold 54/plan 55/plan 56/plan 57/plan '
           '57/follow 58/plan 59/plan 60/plan 61/plan 62/plan 62b/plan 63/plan').split()


def job_list():
    seen = set()
    for source in SOURCES:
        s = json.loads((ROOT/(source+'.json')).read_bytes())
        stage = '571' if source == '57/follow' else source.split('/')[0]
        for j, g in enumerate(s['packets']):
            if (stage,j) in {('55',0),('571',1)}:
                continue  # former regression packet and cross-document repeated page
            split = 'train'
            if stage in ('59', '60') or (stage == '63' and s['tracks'][j] == 'new'):
                split = 'cal'
            docs = []
            for k in g:
                d = s['docs'][k]
                if set(d['pixels']) & seen:
                    raise ValueError(('overlap', source,k))
                seen.update(d['pixels'])
                issuer = d.get('issuer') or urlparse(d['url']).hostname.removeprefix('www.')
                docs.append(dict(key=k, issuer=issuer, pages=d['pages']))
            yield dict(source=source, stage=stage, packet=j+1, split=split, docs=docs), s, g


def read(pdf, dual=False, *, page_observer=None):
    """Render and obtain text independently of any training/evaluation identifiers."""
    with fitz.open(stream=pdf, filetype='pdf') as doc:
        if doc.needs_pass or not 1 <= len(doc) <= 20:
            raise ValueError('unsupported packet')
        images, native, crops = [], [], {}
        for i, page in enumerate(doc):
            w, h = page.rect.width, page.rect.height
            scale = min(288/w, 400/h)
            pix = page.get_pixmap(matrix=fitz.Matrix(scale,scale), colorspace=fitz.csGRAY)
            im = Image.frombytes('L',(pix.width,pix.height),pix.samples)
            images.append(np.asarray(im.resize((64,80),Image.Resampling.BOX)))
            text = normalize(page.get_text(sort=True))
            native.append(text)
            if page_observer is not None:
                page_observer(page, images[-1], text)
            if dual or len(re.findall('[가-힣]',text[:120])) < 6:
                scale = min(1100/w, 340/(h*.18))
                crops[i] = page.get_pixmap(matrix=fitz.Matrix(scale,scale),
                    clip=fitz.Rect(0,0,w,h*.18),colorspace=fitz.csGRAY).tobytes('png')
    with ThreadPoolExecutor(3) as pool:
        alt = {i:normalize(s) for i,s in zip(crops,pool.map(ocr,crops.values()),strict=True)}
    texts = [alt.get(i,'') if len(re.findall('[가-힣]',s[:120])) < 6 else s
             for i,s in enumerate(native)]
    return np.stack(images), texts, [alt.get(i, t) for i,t in enumerate(texts)], len(crops)


def prepare(root):
    folder = root/'features64'
    folder.mkdir(exist_ok=True)
    jobs = list(job_list())
    splits = [{d['issuer'] for meta,_,_ in jobs if meta['split']==split for d in meta['docs']}
              for split in ('train','cal')]
    if splits[0] & splits[1]:
        raise ValueError(('shared issuer', splits[0]&splits[1]))
    for num,(meta,s,g) in enumerate(jobs):
        file = folder/f'{num:03}.npz'
        if file.exists():
            continue
        cache = root/meta['stage']
        pdf = assemble(s,g,cache) if 'sources' in s else merge(g,s['docs'],cache)
        if [sha(im.tobytes()) for im in render(pdf)] != [
                h for k in g for h in s['docs'][k]['pixels']]:
            raise ValueError(('pixel mismatch',num))
        both = meta['split']=='cal' or num%3==0 or meta['stage'] in ('62b','63')
        im,txt,alt,n = read(pdf,both)
        info = json.dumps([meta,txt,alt,n],ensure_ascii=False).encode()
        np.savez_compressed(file,images=im,info=np.frombuffer(info,dtype=np.uint8))
        print(num,meta['source'],meta['packet'],len(txt),n,flush=True)


if __name__=='__main__':
    prepare(Path(sys.argv[1]))
