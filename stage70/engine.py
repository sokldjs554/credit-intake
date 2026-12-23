"""Single shared read. Select scan specialist using actual OCR fallback status."""
import json,sys
from pathlib import Path
import torch
from stage69.engine import load as baseline
from stage68b.engine import compare as previous
from stage69.features import describe,geometry
from stage69.policy import decide as older
from .train import load,predict,R
from .extract import descriptor

def setup(root):
    return baseline(root),{m:load(R/(m+'.pt')) for m in ['native','native_plain','scan','scan_plain']}

def scores(r,visual,models):
    mode='scan' if r['ocr'] else 'native'
    return dict(mode=mode,visual=visual,scores=predict(models[mode],r,visual),
                plain=predict(models[mode+'_plain'],r,visual))

def development(out):
    cache={(i,v):x for s,i,v,x in map(json.loads,(R/'visual.jsonl').read_text().splitlines()) if s=='69'}
    s=json.loads((R.parent/'69/plan.json').read_bytes())
    models={m:load(R/(m+'.pt')) for m in ['native','native_plain','scan','scan_plain']}
    with out.open('x') as f:
        for r in map(json.loads,(R.parent/'69/output.jsonl').read_text().splitlines()):
            i,v=r['packet'],r['group']
            x=cache[i,'original' if v in ('reordered','repeat') else v]
            if v=='reordered':
                n=s['docs'][s['packets'][i-1][0]]['pages']
                x=x[n:]+x[:n]
            print(json.dumps(dict(group=v,packet=i,**scores(r,x,models)),separators=(',',':')),file=f)

def compare(pdf,bundle):
    from .policy import decide
    from time import perf_counter_ns as tick
    (models,head),nets=bundle
    features,visual=[],[]
    def collect(page,arr,text):
        features.append(describe(page,arr,text))
        visual.append(descriptor(arr))
    t=tick()
    r=previous(pdf,models,page_observer=collect)
    r['features']=geometry(features)
    r['layout']=older(r,head)
    t1=tick()
    r.update(scores(r,visual,nets))
    r['guard']=decide(r)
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
    r=compare(args.pdf.read_bytes(),setup(args.root))
    print(json.dumps({k:report(dict(outputs=r[k],ocr=r['ocr'])) for k in ('candidate','layout','guard')},
                     ensure_ascii=False,indent=2))
