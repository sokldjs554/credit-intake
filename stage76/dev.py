"""Re-read the previous holdout, now restricted to development."""
from stage75.plan import jobs,R
from stage59.data import packet
from stage67.bench import variant
from pathlib import Path
import json,sys
from time import perf_counter_ns
from .reader import Pool
from .region import scan


def run(root):
    with Pool() as pool:
        for (v,i,s,g),line in zip(jobs(),(R/'output.jsonl').read_bytes().splitlines(),strict=True):
            if v=='repeat':
                continue
            r=json.loads(line)
            pdf=variant(packet(s,g,root/'75'),v)
            start=perf_counter_ns()
            regions=scan(pdf,dict(r,new=r['old']),pool)
            print(json.dumps([v,i,regions,(perf_counter_ns()-start)/1e6],ensure_ascii=False),flush=True)


if __name__=='__main__':
    run(Path(sys.argv[1]))
