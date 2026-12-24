"""Single shared read. Select scan specialist using actual OCR fallback status."""
import json,sys
from pathlib import Path
import torch
from stage68.engine import compare as first
from stage68b.policy import structure, decide as second
from stage69.features import describe,geometry
from stage69.policy import decide as older
from stage70.extract import descriptor
from stage70.engine import scores,setup as parent
from stage70.policy import decide as guard
from .policy import cues,decide
from .plan import R

def setup(root):
    return parent(root),json.loads((R/'model.json').read_bytes())

def compare(pdf,bundle,*,observe=None):
    from time import perf_counter_ns as tick
    ((models,head),nets),model=bundle
    features,visual=[],[]
    def collect(page,arr,text):
        features.append(describe(page,arr,text))
        visual.append(descriptor(arr))
    t=tick()
    texts=[]
    r=first(pdf,models,page_observer=collect,observe=texts.extend)
    r['structure']=structure(texts)
    r['initial']=r['candidate']
    r['candidate']=second(r)
    r['features']=geometry(features)
    r['layout']=older(r,head)
    r.update(scores(r,visual,nets))
    r['guard']=guard(r)
    t1=tick()
    if observe is not None:
        observe(tuple(texts))
    r['cues']=cues([t[:160] for t in texts])
    r['new']=decide(r,model)
    r.update(shared_ms=(t1-t)/1e6,additional_ms=(tick()-t1)/1e6)
    return r

if __name__=='__main__':
    import argparse
    from stage65.infer import report
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    args=ap.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize file')
    from hashlib import sha256
    pdf=args.pdf.read_bytes()
    r=compare(pdf,setup(args.root))
    result={k:report(dict(outputs=r[k],ocr=r['ocr'])) for k in ('candidate','layout','guard','new')}
    print(json.dumps(dict(result,pdf=sha256(pdf).hexdigest()),ensure_ascii=False,indent=2))
