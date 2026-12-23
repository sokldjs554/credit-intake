"""Portable timing harness shared by notebook and CPU smoke test."""
import hashlib
import io
import json
import math
from pathlib import Path
from statistics import median
import time
import torch


def benchmark(model_cls,blobs,expected,device='cuda',repeats=100):
    if device=='cuda' and not torch.cuda.is_available():
        raise RuntimeError('Kaggle Settings에서 GPU를 켠 뒤 Run All을 실행하세요.')
    if device=='cuda':
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
    torch.set_num_threads(1)
    torch.manual_seed(670)
    rows=[]
    nets=[]
    for name in ('focus','order'):
        data=blobs[name]
        if hashlib.sha256(data).hexdigest()!=expected[name]:
            raise ValueError('weight mismatch')
        m=model_cls()
        m.load_state_dict(torch.load(io.BytesIO(data),map_location='cpu',weights_only=True))
        nets.append(m.eval())
    result=dict(device=device,torch=str(torch.__version__),cuda=torch.version.cuda,
                gpu=torch.cuda.get_device_name(0) if device=='cuda' else None,
                weights=expected,seed=670,input='synthetic tensors, no OCR or files',rows=rows)
    def sync():
        if device=='cuda':
            torch.cuda.synchronize()
    with torch.inference_mode():
        for pages in (3,8,14):
            x=torch.rand(pages,1,80,64)
            t=torch.randn(pages-1,296)
            cpu=[m.cpu()(x,t) for m in nets]
            x,t=x.to(device),t.to(device)
            for m in nets:
                m.to(device)
            for count in (1,2):
                for _ in range(15):
                    for m in nets[:count]:
                        m(x,t)
                sync()
                if device=='cuda':
                    torch.cuda.reset_peak_memory_stats()
                durations=[]
                for _ in range(repeats):
                    start=time.perf_counter_ns()
                    pred=[m(x,t) for m in nets[:count]]
                    sync()
                    durations.append((time.perf_counter_ns()-start)/1e6)
                peak=torch.cuda.max_memory_allocated() if device=='cuda' else None
                delta=max((a.cpu()-b).abs().max().item() for a,b in zip(pred,cpu))
                if not math.isfinite(delta) or delta>.01:
                    raise ValueError('CPU/GPU output mismatch')
                row=dict(pages=pages,passes=count,p50_ms=median(durations),
                         p95_ms=sorted(durations)[math.ceil(.95*repeats)-1],peak_bytes=peak,
                         max_abs_diff=delta,ms=durations)
                print(pages,count,round(row['p50_ms'],4),round(row['p95_ms'],4),peak)
                rows.append(row)
    return result
