"""Compare Triton binary HTTP with a warmed ORT session on identical real model inputs."""
import argparse
import hashlib
import json
import statistics
import time
import urllib.request as http
from pathlib import Path
import numpy as np
from serving.split_pdf import render_pages,ocr,normalized,batch_hints,footer_features
from tools.check_quant import cpu_session
from tools.recheck_packet import ROOT

def infer(base,feed):
    meta=dict(inputs=[dict(name=k,shape=list(v.shape),datatype='FP32',parameters=dict(binary_data_size=v.nbytes))
                      for k,v in feed.items()],outputs=[dict(name='logits',parameters=dict(binary_data=True))])
    header=json.dumps(meta).encode()
    req=http.Request(base+'/v2/models/boundary/infer',data=header+b''.join(x.tobytes() for x in feed.values()),
                     headers={'Inference-Header-Content-Length':str(len(header)),'Content-Type':'application/octet-stream'})
    with http.urlopen(req,timeout=60) as r:
        info=json.loads(r.read(int(r.headers['Inference-Header-Content-Length'])))
        out=info['outputs'][0]
        assert out['name']=='logits' and out['datatype']=='FP32'
        return np.frombuffer(r.read(),dtype='<f4').reshape(out['shape'])

def bench(args):
    base='http://127.0.0.1:'+str(args.port)
    graph=args.cache/'packet11-int8.onnx'
    sha=hashlib.sha256(graph.read_bytes()).hexdigest()
    assert sha==json.loads((ROOT/'records/11/split.json').read_text())['model_sha256']
    session=cpu_session(graph)
    with http.urlopen(base+'/v2',timeout=15) as r:version=json.load(r)['version']
    cases=[]
    for k in ['H07','H02','H06']:
        pdf=(args.samples/k/'input.pdf').read_bytes()
        _,pages=render_pages(pdf)
        texts=[ocr(i) for i in pages]
        feed=dict(pages=normalized(pages,range(len(pages))).numpy(),
                  hints=batch_hints(list(zip(texts,texts[1:])),footer_features).numpy())
        ref=session.run(['logits'],feed)[0]
        if args.save:
            args.save.mkdir(parents=True,exist_ok=True)
            np.savez_compressed(args.save/(k+'.npz'),**feed,ref=ref)
        times={'ort':[],'triton_http':[]}
        worst=flips=0
        for i in range(13):
            for method in (list(times) if i%2 else list(times)[::-1]):
                start=time.perf_counter()
                y=infer(base,feed) if method=='triton_http' else session.run(['logits'],feed)[0]
                elapsed=1000*(time.perf_counter()-start)
                assert y.shape==ref.shape and np.isfinite(y).all()
                worst=max(worst,float(np.max(np.abs(ref-y))))
                flips=max(flips,int(((y>=0)!=(ref>=0)).sum()))
                if i>=3:times[method].append(round(elapsed,3))
        cases.append(dict(case=k,pages=len(pages),logits=ref.tolist(),max_delta=worst,max_flips=flips,ms=times,
                          median={m:statistics.median(t) for m,t in times.items()}))
        print(k,cases[-1]['median'],worst,flips,flush=True)
    args.out.write_text(json.dumps(dict(triton=version,sha256=sha,warmups=3,cases=cases),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('cache','samples','out'):p.add_argument(name,type=Path)
    p.add_argument('--save',type=Path)
    p.add_argument('--port',type=int,default=8956)
    bench(p.parse_args())
