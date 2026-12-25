"""Replay every historical packet with a changed relation on the development case."""
from stage79b.plan import jobs,R
from .engine import setup,Pool,compare
from pathlib import Path
from stage59.data import packet
from stage67.bench import variant
import json,sys,torch

def run(root,out):
    torch.set_num_threads(1)
    model=setup(root)
    saved={(r['group'],r['packet']):r for r in map(json.loads,(R/'output.jsonl').read_bytes().splitlines())}
    with Pool() as pool,out.open('x') as f:
        for v,i,s,g in jobs():
            if i!=2 or v=='repeat':
                continue
            r=compare(variant(packet(s,g,root/'79b'),v),model,pool)
            if r['prior80']!=saved[v,i]['new']:
                raise ValueError('unmatched baseline')
            print(v,r['relation'],[x['split'] for x in r['new']],flush=True)
            print(json.dumps(dict(group=v,packet=i,relation=r['relation'],new=r['new'])),file=f)
if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
