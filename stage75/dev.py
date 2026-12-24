"""Run just the additional crop path on archived development inputs."""
from stage74.plan import jobs,R
from stage59.data import packet
from stage67.bench import variant
from .region import scan
from pathlib import Path
import json,sys

def run(root):
    for (v,i,s,g),line in zip(jobs(),(R/'output.jsonl').read_bytes().splitlines(),strict=True):
        r=json.loads(line)
        if v=='repeat':
            continue
        regions=scan(variant(packet(s,g,root/'74'),v),r)
        print(json.dumps([v,i,regions],ensure_ascii=False),flush=True)

if __name__=='__main__':
    run(Path(sys.argv[1]))
