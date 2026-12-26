"""Inference with optional matching public notice and no source metadata."""
import argparse,json,sys,fitz,torch
from time import perf_counter_ns as tick
from pathlib import Path
from stage81.engine import original,setup,Pool,heading,roster,notice_text,recover,decide81,inspect
from stage81b.policy import extract,revise
from .policy import observe,warn
def compare(pdf,models,pool,notice=None):
    if len(pdf)>25*1024**2 or (notice and len(notice)>25*1024**2):
        raise ValueError('oversize PDF')
    t=tick()
    texts=[]
    r=original(pdf,models,pool,texts)
    mid=tick()
    r['prior81']=r.pop('new')
    r['first_title']=[heading(x) for x in texts]
    r['list81']=roster(notice_text(notice))
    r['retried']=recover(pdf,pool,r)
    r['title81']=[s or r['retried'].get(str(i),{}).get('title','') for i,s in enumerate(r['first_title'],1)]
    r['stage81']=decide81(r)
    r['bare']=decide81(r,listed=False)
    r['structure81']=extract(texts)
    r['stage81b']=revise(r)
    r['body']=observe(texts)
    r['new']=warn(r)
    end=tick()
    r['ms81']=[(mid-t)/1e6,(end-mid)/1e6]
    return r

if __name__=='__main__':
    fitz.set_messages(stream=sys.stderr)
    p=argparse.ArgumentParser()
    p.add_argument('pdf',type=Path)
    p.add_argument('--notice',type=Path)
    p.add_argument('--root',type=Path,default=Path('local'))
    a=p.parse_args()
    torch.set_num_threads(1)
    with Pool() as pool:
        pdf=a.pdf.read_bytes()
        notice=a.notice.read_bytes() if a.notice else None
        print(json.dumps(inspect(pdf,compare(pdf,setup(a.root),pool,notice)),indent=2))
