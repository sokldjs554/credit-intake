import fitz,sys; fitz.set_messages(stream=sys.stderr)
import json,sys
from collections import Counter
from pathlib import Path
from time import perf_counter
from hashlib import sha256
import torch
from stage86c.engine import compare,setup,runtime,Pool
from stage86c.plan import jobs
from stage81.bench import inputs
def main(root):
    torch.set_num_threads(1)
    models,head=setup(root),runtime()
    rows=[]
    flags=Counter()
    with Pool() as pool:
        for (v,i,s,g),line in zip(jobs(),open('records/86c/output.jsonl'),strict=True):
            if v=='repeat':continue
            pdf,n=inputs(s,g,root/'86c',v)
            before=json.loads(line)
            start=perf_counter()
            r=compare(pdf,models,pool,head,n)
            total=(perf_counter()-start)*1e3
            assert r['safe']==before['safe'],(v,i)
            for e in r['safe']:
                if e['review']: flags.update(e['flags'])
            rows.append(dict(group=v,i=i,ms=total,read=r['read_ms'],legacy=r['prior_extra_ms'],
                             scan=r['recovery_ms'],suffix=total-r['ms81'][0],
                             fallback=r['ocr'],calls=sum(r['calls']),review=sum(bool(e['review']) for e in r['safe'])))
    return dict(overlapping_flags=flags,times=rows)
if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1])),indent=2))
