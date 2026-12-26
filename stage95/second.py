"""Execute Qwen locally on two public pages per selected case; never upload images."""
import json,sys,hashlib
from pathlib import Path
from .vlm import pair,select,infer
from .plan import jobs
from stage81.bench import inputs
def tasks(source,cache):
    with Path(source).open() as stream:
        group=json.loads(next(stream))
    picks=select(group['rows'])
    if group['group']!='original' or picks!={int(k):v for k,v in group['picks'].items()}:
        raise ValueError('selection')
    for v,i,s,g in jobs():
        if v!='original' or i not in picks:continue
        pdf,_=inputs(s,g,cache,v)
        # inputs() validates every rendered page hash. PDF trailer IDs vary by run.
        if group['times'][i-1]['packet']!=i:
            raise ValueError('image alignment')
        imgs=pair(pdf,picks[i])
        yield dict(packet=i,right=picks[i],pixels=hashlib.sha256(b''.join(p.tobytes() for p in imgs)).hexdigest()),imgs
def run(model,cache,path,out):
    import torch,transformers,fitz
    fitz.set_messages(stream=sys.stderr)
    from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
    torch.set_num_threads(3)
    for i,digest in enumerate(['41a8895c164b4d32bae6b302f4603fcbc1797f32dafa45c7e9bcda23c6755df8','365531ff8752420e89dee707b79d021fb2d6e25abafe486f080555a4fe6972e4'],1):
        with (model/f'model-0000{i}-of-00002.safetensors').open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError('weights')
    proc=AutoProcessor.from_pretrained(model,local_files_only=True)
    net=Qwen2_5_VLForConditionalGeneration.from_pretrained(model,dtype=torch.bfloat16,attn_implementation='sdpa',local_files_only=True).eval()
    with out.open('x') as f:
        for info,imgs in tasks(path,cache):
            res=infer(net,proc,imgs)
            print(json.dumps(dict(**info,**res,device='cpu',torch=torch.__version__,transformers=transformers.__version__)),file=f,flush=True)
            print(info['packet'],res['ms'],flush=True)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
