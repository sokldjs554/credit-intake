"""Paired image ablation, same question, unchanged model."""
import sys
import json
from pathlib import Path
from time import perf_counter
from hashlib import sha256
import torch
from stage115.vision import cases,PROMPT,parse
from . import plan


def run(model,folder,dest):
    from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
    torch.set_num_threads(3)
    proc=AutoProcessor.from_pretrained(model,local_files_only=True)
    net=Qwen2_5_VLForConditionalGeneration.from_pretrained(
        model,dtype=torch.bfloat16,attn_implementation="sdpa",local_files_only=True).eval()
    with dest.open('x') as f,torch.inference_mode():
        for i,p,image,lines in cases(folder,plan):
            question=PROMPT.format(*lines)
            for visual in [True,False]:
                start=perf_counter()
                content=([dict(type='image')] if visual else [])+[dict(type='text',text=question)]
                text=proc.apply_chat_template([dict(role='user',content=content)],tokenize=False,add_generation_prompt=True)
                data=proc(text=[text],images=[image] if visual else None,return_tensors='pt')
                out=net.generate(**data,max_new_tokens=4,do_sample=False)
                raw=proc.decode(out[0,data.input_ids.size(1):],skip_special_tokens=True)
                row=dict(packet=i,right=p,visual=visual,raw=raw,answer=parse(raw),
                         digest=sha256((image.tobytes() if visual else b'')+question.encode()).hexdigest(),
                         ms=round(1000*(perf_counter()-start),2))
                print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
                print(i,p,visual,flush=True)


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
