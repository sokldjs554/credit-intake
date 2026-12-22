"""Build image-only packets. Freeze before computing any held-out model scores."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import json
import tarfile
import urllib.request

import numpy as np
import pypdfium2 as pdfium
from PIL import Image
from tools.field_trial import sources,render,sha

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'records/46'
def manifest(rel):
    return json.loads((ROOT/'records'/rel).read_text())

def fetch(path,url,limit,expected):
    if not path.is_file():
        headers={'Range':f'bytes=0-{limit-1}'} if path.name=='part1' else {}
        with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=90) as f:
            data=f.read(limit)
        if sha(data)!=expected:
            raise ValueError('source changed: '+path.name)
        path.write_bytes(data)
    data=path.read_bytes()
    if sha(data)!=expected:
        raise ValueError('cache mismatch: '+path.name)
    return data

def rvl(folder):
    try:
        with tarfile.open(folder/'part1','r|gz') as tar:
            for i,m in enumerate(tar):
                if not m.isfile() or not m.name.lower().endswith('.pdf') or i<16:
                    continue
                t=m.name.split('/')[-2]
                if t in ('budget','email','form'):
                    data=tar.extractfile(m).read()
                    yield t,data
    except (EOFError,tarfile.ReadError):
        pass  # SHA-locked prefix may terminate inside the following archive member

def references(cache22,cache25):
    cache22.mkdir(parents=True,exist_ok=True)
    cache25.mkdir(parents=True,exist_ok=True)
    meta=manifest('22/field-manifest.json')
    fetch(cache22/'part1','https://huggingface.co/datasets/jordyvl/rvl_cdip_n_mp/resolve/main/data.tar.gz',
          50331648,'1e2fd1c6782ed30384dfadedb55089b69e7a3513731581e1f088a74641a908a0')
    for k,r in meta['docs'].items():
        if r['kind']=='irs':
            fetch(cache22/k,'https://www.irs.gov/pub/irs-pdf/'+k+'.pdf',12000000,r['digest'])
    docs=sources(cache22)
    if {k:v[1] for k,v in docs.items()}!={k:r['digest'] for k,r in meta['docs'].items()}:
        raise ValueError('reference mismatch')
    for g in manifest('25/forms.json'):
        for r in g['documents']:
            k=r['key']
            data=fetch(cache25/k,r['url'],10000000,r['sha256'])
            docs[k]=('kr',r['sha256'],render(data))
    return docs

def signature(im):
    v=np.asarray(im.convert('L').resize((64,88)),dtype='float32').flatten()
    v-=v.mean()
    return v/max(1e-8,float(np.linalg.norm(v)))

def select(refs,cache22,folder):
    urls=json.loads((folder/'urls.json').read_text())
    candidates=[('rvl',t,'',b) for t,b in rvl(cache22)]
    for key,url in urls.items():
        if (folder/key).is_file():
            domain='kr' if key.startswith('f') else 'irs'
            candidates.append((domain,domain,url,(folder/key).read_bytes()))
    previous={h for _,h,_ in refs.values()}
    seen=[signature(im) for _,_,ims in refs.values() for im in ims]
    # Exclude additional previously downloaded Korean forms even if not used in 25.
    counters=Counter()
    pool=[]
    for domain,t,url,b in sorted(candidates,key=lambda c:sha(c[3])):
        if sha(b) in previous:
            counters['prior']+=1
            continue
        try:
            with closing(pdfium.PdfDocument(b)) as pdf:
                if not (2 if domain=='rvl' else 1)<=len(pdf)<=6:
                    counters['length']+=1
                    continue
            ims=render(b)
        except (pdfium.PdfiumError,ValueError):
            counters['invalid']+=1
            continue
        v=[signature(p) for p in ims]
        if any(np.linalg.norm(x)<.99 or float((np.array(seen+v[:i])@x).max())>=.985
               for i,x in enumerate(v)):
            counters['similar_or_blank']+=1
            continue
        seen.extend(v)
        previous.add(sha(b))
        pool.append(dict(domain=domain,kind=t,url=url,digest=sha(b),pages=len(v),
                         pixels=[sha(p.tobytes()) for p in ims]))
    groups=[]
    for domain,n in [('kr',36),('irs',18),('rvl',18)]:
        items=[d for d in pool if d['domain']==domain]
        print(domain,len(items),Counter(d['pages'] for d in items))
        multi=[r for r in items if r['pages']>1]
        single=[r for r in items if r['pages']==1]
        limit=n-n//4
        chosen=(multi[:limit]+single+multi[limit:])[:n]
        chosen.sort(key=lambda d:d['digest'])
        for i in range(0,len(chosen)-2,3):
            groups.append(chosen[i:i+3])
    return dict(groups=groups,excluded=dict(counters),available=len(pool),candidates=len(candidates))

def held(cache22,folder):
    folder.mkdir(exist_ok=True,parents=True)
    archive={sha(data):data for _,data in rvl(cache22)}
    for group in manifest('46/manifest.json')['groups']:
        packet=[]
        for r in group:
            h=r['digest']
            b=fetch(folder/h,r['url'],1250000,h) if r['url'] else archive[h]
            ims=render(b)
            if [sha(p.tobytes()) for p in ims]!=r['pixels'] or len(ims)!=r['pages']:
                raise ValueError('rendering mismatch')
            packet.append(ims)
        yield group[0]['domain'],packet

if __name__=='__main__':
    import sys
    c22,c25,new=map(Path,sys.argv[1:])
    refs=references(c22,c25)
    spec=select(refs,c22,new)
    with (OUT/'manifest.json').open('x') as f:
        json.dump(spec,f,indent=2)
    print(spec['excluded'],len(spec['groups']))
