"""One rendering and OCR pass, two visual networks. No shared mutable buffers."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns
import torch
from stage65.infer import load, report
from stage66.infer import extract
from .policy import decide,anchored
from .plan import R


def setup(folder,policy_file):
    policy=json.loads(policy_file.read_bytes())
    meta=json.loads((folder/'training.json').read_bytes())['variants']
    if any(policy[k]!=meta[v]['digest'] for k,v in [('digest','uniform'),('second','sequence')]):
        raise ValueError('model and policy mismatch')
    return load(folder,'uniform')[0],load(folder,'sequence')[0],policy


def run(pdf,bundle,strict=False):
    start=perf_counter_ns()
    uniform,weighted,policy=bundle
    second=[]

    def both(*args):
        second.extend(weighted(*args).tolist())
        return uniform(*args)

    row,timing=extract(pdf,both)
    row['second']=second
    outputs=decide(row,policy)
    row['outputs']=anchored(row,outputs) if strict else outputs
    timing['total_ms']=(perf_counter_ns()-start)/1e6
    return row,timing


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path)
    parser.add_argument('--model',type=Path,default=Path('local/models65'))
    parser.add_argument('--policy',type=Path,default=R/'policy.json')
    parser.add_argument('--strict',action='store_true')
    args=parser.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('oversize')
    row,ms=run(args.pdf.read_bytes(),setup(args.model,args.policy),args.strict)
    print(json.dumps(dict(**report(row),timing=ms),indent=2))
