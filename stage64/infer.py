"""Local inference without reading a dataset manifest or ground truth."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns
import numpy as np
import torch

from .data import read, sha
from .model import Boundary, ink, pair_text
from .calibrate import apply


def load(folder, mode='fusion'):
    reports = json.loads((folder/'training.json').read_bytes())
    entry = reports['variants'][mode]
    model = Boundary('fusion' if mode=='uniform' else mode)
    model.load_state_dict(torch.load(folder/(mode+'.pt'), map_location='cpu',weights_only=True))
    if sha(b''.join(x.numpy().tobytes() for x in model.state_dict().values()))!=entry['digest']:
        raise ValueError('incorrect model')
    return model.eval(), entry['policy']


def prepare(pdf):
    if len(pdf)>25*1024**2 or not pdf.startswith(b'%PDF-'):
        raise ValueError('invalid PDF')
    x,t,_,count = read(pdf)
    images = ink(x)
    texts = [pair_text(a,b) for a,b in zip(t,t[1:])]
    pairs = torch.stack((images[:-1],images[1:]),dim=1)
    return (pairs,torch.from_numpy(np.array(texts,np.float32))), count


@torch.inference_mode()
def predict(model, inp):
    return model(*inp).tolist() if len(inp[0]) else []


def run(pdf,bundle):
    start = perf_counter_ns()
    inp,count = prepare(pdf)
    ready = perf_counter_ns()
    logits = predict(bundle[0],inp)
    end = perf_counter_ns()
    proposals = [apply(z,bundle[1]) for z in logits]
    total = perf_counter_ns()
    return dict(ocr=count, logits=logits, outputs=proposals),dict(
        read_ms=(ready-start)/1e6, model_ms=(end-ready)/1e6, total_ms=(total-start)/1e6)


def report(row):
    edges = []
    for i,entry in enumerate(row['outputs'],2):
        edges.append(dict(left=i-1,right=i,p_start=entry['p'],split=entry['split'],
                          review=entry['review'],decision=None if entry['review'] else entry['split']))
    return dict(pages=len(edges)+1,ocr_pages=row['ocr'],pairs=edges,automatic_registration=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path)
    parser.add_argument('--model',type=Path,default=Path('local/models64'))
    args=parser.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size > 25*1024**2:
        raise ValueError('oversized')
    row,ms=run(args.pdf.read_bytes(),load(args.model))
    print(json.dumps(dict(**report(row),timing=ms),indent=2))
