"""Process one PDF. Caller never supplies document IDs or annotations."""
import re
from time import perf_counter_ns as clock
from concurrent.futures import ThreadPoolExecutor
import torch
import fitz
from stage52.read import ocr
from stage62.policy import normalize
from stage64.data import read
from stage65.model import inputs
from stage66.infer import evidence
from .policy import uncertain,reread,decide


def signals(a,b):
    d=evidence(a,b)
    d.update(back=d['back'] or bool(re.search(r'뒷쪽|뒤면|뒤쪽|뒷면|[2-9]쪽중[2-9]쪽',b[:22])),
             section=bool(re.match(r'^[②-⑳Ⅱ-Ⅹ]|^[2-9][.-][0-9]|^제[2-9]장',b)),
             legal=bool(re.search('동의서|서약서|확약서|각서|승낙서',b[:42])),
             prev_title=bool(re.search('신청서|청구서|동의서',a[:45])))
    return d


def recover(pdf,indices):
    # Re-render just the top quarter. An enlarged JPEG cannot restore lost pixels.
    crops=[]
    with fitz.open(stream=pdf,filetype='pdf') as f:
        for i in indices:
            page=f[i]
            w,h=page.rect.width,page.rect.height
            scale=min(1650/w,570/(.24*h))
            crops.append(page.get_pixmap(matrix=fitz.Matrix(scale,scale),
                         clip=fitz.Rect(0,0,w,h*.24),colorspace=fitz.csGRAY).tobytes('png'))
    with ThreadPoolExecutor(3) as pool:
        return {i:normalize(t) for i,t in zip(indices,pool.map(ocr,crops),strict=True)}


def backend(folder,name):
    if name in ('fp32','int8'):
        import onnxruntime as ort
        options=ort.SessionOptions()
        options.intra_op_num_threads=1
        options.inter_op_num_threads=1
        file='focus.onnx' if name=='fp32' else 'focus-int8.onnx'
        session=ort.InferenceSession(str(folder/file),options,providers=['CPUExecutionProvider'])
        def predict(x,t):
            return session.run(None,dict(images=x.numpy(),pairs=t.numpy()))[0].tolist()
        return predict
    from .export import load,One
    net=One(load(folder,name)).eval()
    return lambda x,t: net(x,t).tolist()


@torch.inference_mode()
def run(pdf,primary,second,policy=None,mode='select',retry=True):
    if mode not in ('select','always','single') or not pdf.startswith(b'%PDF-') or len(pdf)>25*1024**2:
        raise ValueError('unsupported PDF or mode')
    start=clock()
    x,text,_,n=read(pdf)
    h=[signals(a,b) for a,b in zip(text,text[1:])]
    args=inputs(x,text) if h else ()
    t0=clock()
    z=primary(*args) if h else []
    t1=clock()
    mask=[mode=='always' or (mode=='select' and uncertain(v,a)) for v,a in zip(z,h,strict=True)]
    w=z.copy()
    if any(mask):
        # One complete BiGRU call preserves context. Fuse only requested pairs.
        other=second(*args)
        w=[b if pick else a for pick,a,b in zip(mask,z,other,strict=True)]
    t2=clock()
    targets=[i+1 for i,(v,a) in enumerate(zip(z,h)) if n and retry and reread(v,a)]
    alt=recover(pdf,targets) if targets else {}
    k=[signals(text[i],alt[i+1]) if i+1 in alt else a for i,a in enumerate(h)]
    t3=clock()
    row=dict(z=z,w=w,h=h,k=k,ocr=n,mask=mask,retry_pages=[i+1 for i in targets])
    if policy:
        row['outputs']=decide(row,policy)
    return row,dict(total_ms=(clock()-start)/1e6,read_ms=(t0-start)/1e6,
                    model_ms=(t2-t0)/1e6,retry_ms=(t3-t2)/1e6,primary_ms=(t1-t0)/1e6)
