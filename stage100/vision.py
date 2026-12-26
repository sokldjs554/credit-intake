"""Pair-level evidence, no modification to the boundary proposals."""
import json
import hashlib
import sys
from pathlib import Path
from stage95.vlm import pair, infer
from stage95.trace_cpu93 import Capture
from stage95.plan import jobs, R

def view(pdf, right, name):
    if name == 'full':
        return pair(pdf, right)
    if name != 'detail':
        raise ValueError(name)
    import fitz
    from PIL import Image
    with fitz.open(stream=pdf, filetype='pdf') as doc:
        if not 2 <= right <= len(doc):
            raise ValueError('page')
        result = []
        for i in (right-2,right-1):
            pix = doc[i].get_pixmap(matrix=fitz.Matrix(1.25,1.25), colorspace=fitz.csRGB)
            im = Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
            # Equal output resolution, enlarged central title and page number.
            target = Image.new('RGB',(336,476),'white')
            for box, top, height in [((.14,0,.86,.25),0,164),
                                     ((0,0,1,.27),169,129),
                                     ((0,.77,1,1),303,110),
                                     ((.22,.93,.78,1),417,59)]:
                xy = tuple(round(x*(im.width if j%2==0 else im.height))
                           for j,x in enumerate(box))
                target.paste(im.crop(xy).resize((336,height),Image.Resampling.LANCZOS),(0,top))
            result.append(target)
    return result

def parse(raw):
    s = raw.strip()
    if s in ('START','CONTINUE'):
        return s, 'valid'
    return 'UNKNOWN', 'explicit' if s=='UNKNOWN' else 'empty' if not s else 'format'

def dev(cache):
    from stage81.bench import inputs
    refs = {r['packet']:r for r in map(json.loads,(R.parent/'95/gpu93/cpu-trace.jsonl').read_text().splitlines())}
    for v,i,s,g in jobs():
        if v!='original' or i not in refs:
            continue
        pdf,_ = inputs(s,g,cache,v)
        r=refs[i]
        if pixels(pair(pdf,r['right']))!=r['pixels']:
            raise ValueError('CPU input')
        yield i,r['right'],pdf,['full','detail']
        if i==11:  # diagnostic only: old unselected error, never used at inference
            yield i,9,pdf,['full','detail']

def pixels(imgs):
    return hashlib.sha256(b''.join(im.tobytes() for im in imgs)).hexdigest()

def run(model,tasks,out):
    import fitz,torch,transformers
    fitz.set_messages(stream=sys.stderr)
    from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
    if torch.get_num_threads()!=3:
        raise RuntimeError("Set OMP_NUM_THREADS=3 MKL_NUM_THREADS=3 before starting Python")
    torch.set_num_threads(3)
    for i,digest in enumerate(['41a8895c164b4d32bae6b302f4603fcbc1797f32dafa45c7e9bcda23c6755df8','365531ff8752420e89dee707b79d021fb2d6e25abafe486f080555a4fe6972e4'],1):
        with (model/f'model-0000{i}-of-00002.safetensors').open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError('weights')
    proc=AutoProcessor.from_pretrained(model,local_files_only=True)
    net=Qwen2_5_VLForConditionalGeneration.from_pretrained(model,dtype=torch.bfloat16,attn_implementation='sdpa',local_files_only=True).eval()
    with out.open('x') as f:
        for packet,right,pdf,views in tasks:
            for name in views:
                images=view(pdf,right,name)
                p=Capture(proc)
                finite=[]
                def check_logits(module, inputs, output):
                    finite.append(bool(torch.isfinite(output).all()))
                handle=net.lm_head.register_forward_hook(check_logits)
                try:
                    result=infer(net,p,images)
                finally:
                    handle.remove()
                if not finite or not all(finite):
                    raise ValueError('non-finite vocabulary scores: discard run')
                answer,status=parse(p.raw)
                if result['answer']!=answer:raise ValueError('parser drift')
                row=dict(packet=packet,right=right,view=name,pixels=pixels(images),
                         raw=p.raw,ids=p.ids,status=status,finite=finite,**result,device='cpu',
                         torch=torch.__version__,transformers=transformers.__version__)
                print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
                print(packet,right,name,status,result['ms'],flush=True)

if __name__=='__main__':
    model,cache,out=map(Path,sys.argv[1:])
    run(model,dev(cache),out)
