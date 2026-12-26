"""Pair cold requests with a pre-loaded runtime. Alternate order between runs."""
import fitz,json,sys,torch
from time import perf_counter
from pathlib import Path
from stage86c.bench import setup,Pool,compare,inputs,runtime
from stage86c.plan import jobs
from .fast import FastOCR

def timed(fast,pdf,notice,models,pool,head):
    call = (pdf,models,pool,head,notice)
    start = perf_counter()
    r = fast.run(compare,*call) if fast else compare(*call)
    ms = round(1000*(perf_counter()-start),4)
    return r,dict(ms=ms,read=r['read_ms'],retry=r['prior_extra_ms'],
                  recovery=r['recovery_ms'],**r.get('cache',{}))

def repeat(root):
    fitz.set_messages(stream=sys.stderr)
    torch.set_num_threads(1)
    models,head=setup(root),runtime()
    with Pool() as pool,FastOCR() as fast:
        for repeat in range(3):
            with open('records/86c/output.jsonl') as f:
                for (v,i,s,g),line in zip(jobs(),f,strict=True):
                    if v=='repeat':continue
                    pdf,n=inputs(s,g,root/'86c',v)
                    before=json.loads(line)
                    row=dict(group=v,packet=i,iteration=repeat)
                    for key in (('cold','pooled') if (i+repeat)%2 else ('pooled','cold')):
                        r,row[key]=timed(fast if key=='pooled' else None,pdf,n,models,pool,head)
                        row[key]['aligned']=r['safe']==before['safe']
                    print(json.dumps(row),flush=True)
if __name__=='__main__':repeat(Path(sys.argv[1]))
