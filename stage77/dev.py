"""Development reassessment from the prior frozen records."""
from stage76.plan import jobs,R
from stage59.data import packet
from stage67.bench import variant
from .context import scan
from .policy import route
from pathlib import Path
import json,sys


def run(root):
    for (v,i,s,g),line in zip(jobs(),(R/'output.jsonl').read_bytes().splitlines(),strict=True):
        if v=='repeat':
            continue
        r=json.loads(line)
        r['baseline']=r['new']
        pdf=variant(packet(s,g,root/'76'),v) if any(route(r)) else None
        print(json.dumps([v,i,scan(pdf,r)],ensure_ascii=False),flush=True)


if __name__=='__main__':
    import fitz
    fitz.set_messages(stream=sys.stderr)
    run(Path(sys.argv[1]))
