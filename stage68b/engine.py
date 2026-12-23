"""Single document comparison. The temporary text is never persisted."""
from pathlib import Path
import json,torch
from stage68.engine import compare as first,load,report
from .policy import structure,decide


def compare(pdf,models,*,page_observer=None):
    extra=[]
    r=first(pdf,models,page_observer=page_observer,observe=lambda t:extra.extend(structure(t)))
    r['structure']=extra
    r['initial']=r['candidate']
    r['candidate']=decide(r)
    return r


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('pdf',type=Path)
    ap.add_argument('--root',type=Path,default=Path('local'))
    args=ap.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize file')
    record=compare(args.pdf.read_bytes(),load(args.root))
    print(json.dumps({k:report(dict(outputs=record[k],ocr=record['ocr']))
                      for k in ('legacy','previous','initial','candidate')},ensure_ascii=False,indent=2))
