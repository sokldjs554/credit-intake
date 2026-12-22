import argparse,json
from pathlib import Path
import fitz
import torch
from tools.field_trial import sha,render
from stage46.corpus import manifest,references,fetch
from stage46.propose import Index,ranges
from stage47.headers import evidence,combine

def compare(doc,index):
    # Suppress original file boundaries. Both methods see the same page order.
    pages=render(doc.tobytes())
    labels=[int(x>=.5) for x in index.score(pages)[1:]]
    signals=[evidence(page) for page in doc]
    pred,why=combine(signals,labels)
    return dict(visual=labels,large_title=[int(t is not None) for _,t in signals[1:]],
                combined=pred,reasons=why,registration=False,proposed_ranges=ranges(pred))

def run(args):
    torch.set_num_threads(1)
    refs=references(args.c22,args.c25)
    index=Index(args.model,refs)
    previous={sha(im.tobytes()) for _,_,images in refs.values() for im in images}
    previous.update(k for g in manifest('46/manifest.json')['groups'] for d in g for k in d['pixels'])
    plan=manifest('47/manifest.json')
    previous.update(k for d in plan['dev'] for k in d['pixels'])
    args.folder.mkdir(parents=True,exist_ok=True)
    with args.output.open('x') as stream:
        for i,g in enumerate(plan['groups'],1):
            with fitz.open() as doc:
                truth=[]
                for d in g:
                    data=fetch(args.folder/d['digest'],d['url'],800000,d['digest'])
                    with fitz.open(stream=data,filetype='pdf') as part:
                        if len(part)!=d['pages']:
                            raise ValueError('count')
                        doc.insert_pdf(part)
                        truth.extend(int(p==0) for p in range(len(part)))
                pixels=[sha(im.tobytes()) for im in render(doc.tobytes())]
                if pixels!=sum((r['pixels'] for r in g),[]) or previous.intersection(pixels):
                    raise ValueError('duplicate or re-render mismatch')
                previous.update(pixels)
                result=compare(doc,index)
                print(json.dumps(dict(packet=i,kind=g[0]['kind'],truth=truth[1:],**result)),file=stream,flush=True)
                print(i,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('folder','c22','c25','model','output'):
        p.add_argument('--'+name,type=Path,required=True)
    run(p.parse_args())
