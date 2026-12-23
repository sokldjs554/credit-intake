"""Single PDF inference. Only images and recognized text enter the predictor."""
import argparse
import json
from pathlib import Path
from time import perf_counter_ns
import torch
from stage64.data import read
from .model import Sequence, inputs, cues
from .policy import guard, propose
from .train import digest


def load(folder,name='sequence'):
    cfg=json.loads((folder/'training.json').read_bytes())['variants'][name]
    model=Sequence(name!='local')
    model.load_state_dict(torch.load(folder/(name+'.pt'),map_location='cpu',weights_only=True))
    if digest(model)!=cfg['digest']:
        raise ValueError('incorrect model')
    return model.eval(),cfg['policy']


def signals(a,b):
    c=cues(a,b)
    return dict(number=c[1],same=c[3],back=c[4],continued=c[6],title=c[7],
                signed=c[9],repeat=len(a)>=6 and a[:6]==b[:6])


def prepare(pdf):
    if not pdf.startswith(b'%PDF-') or len(pdf)>25*1024**2:
        raise ValueError('invalid PDF')
    images,t,_,count=read(pdf)
    hints=[signals(a,b) for a,b in zip(t,t[1:])]
    if not hints:
        return None,[],count
    x,features=inputs(images,t)
    return (x,features.unsqueeze(0),torch.tensor([len(hints)])),hints,count


@torch.inference_mode()
def run(pdf,bundle):
    started=perf_counter_ns()
    args,hints,count=prepare(pdf)
    start=perf_counter_ns()
    logits=bundle[0](*args).tolist() if args else []
    end=perf_counter_ns()
    out=guard(propose(logits,bundle[1]),hints)
    stop=perf_counter_ns()
    return dict(ocr=count,outputs=out,logits=logits,hints=hints),dict(
        total_ms=(stop-started)/1e6,read_ms=(start-started)/1e6,model_ms=(end-start)/1e6)


def report(item):
    return dict(pages=len(item['outputs'])+1,ocr_pages=item['ocr'],automatic_registration=False,
                pairs=[dict(left=i-1,right=i,**e) for i,e in enumerate(item['outputs'],2)])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path)
    parser.add_argument('--model',type=Path,default=Path('local/models65'))
    args=parser.parse_args()
    torch.set_num_threads(1)
    if args.pdf.stat().st_size>25*1024**2:
        raise ValueError('file too large')
    item,ms=run(args.pdf.read_bytes(),load(args.model))
    print(json.dumps(dict(**report(item),timing=ms),indent=2))
