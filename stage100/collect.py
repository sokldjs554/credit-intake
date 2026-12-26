"""Generate a raw boundary trace without exposing file names or labels to inference."""
import json
import sys
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import fitz
import torch
from stage81.bench import inputs
from stage86c.engine import setup,runtime,compare,Pool
from stage95.fast import FastOCR
from stage82.download import prepare

def run(plan,root,folder,out):
    torch.set_num_threads(1)
    fitz.set_messages(stream=sys.stderr)
    prepare(folder,plan.spec())
    models,head=setup(root),runtime()
    with Pool() as pool, FastOCR() as fast, out.open("x") as f:
        for group,i,s,g in plan.jobs():
            pdf,notice=inputs(s,g,folder,group)
            start=perf_counter()
            row=fast.run(compare,pdf,models,pool,head,notice)
            ms=round(1000*(perf_counter()-start),4)
            keep="new safe prior81 prior78 window visual heads h signs z ocr p84".split()
            item={k:row[k] for k in keep}
            item.update(group=group,packet=i,ms=ms,cache=row['cache'],
                        pdf_sha256=sha256(pdf).hexdigest())
            print(json.dumps(item,separators=(',',':')),file=f,flush=True)
            print(group,i,ms,flush=True)

if __name__=='__main__':
    if sys.argv[1]=='dev':
        from stage95 import plan
    elif sys.argv[1]=='blind':
        from . import plan
    else:
        raise ValueError("dev or blind")
    run(plan,*map(Path,sys.argv[2:]))
