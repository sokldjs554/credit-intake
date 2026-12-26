"""Probe order effects by exchanging the names of the options on identical images."""
from hashlib import sha256
from pathlib import Path
import json, sys
from time import perf_counter
from stage115.vision import PROMPT, cases


def decide(a,b):
    # Both inputs are log P(A) - log P(B). Only the first prompt maps A to start.
    from math import isfinite
    if not all(map(isfinite,(a,b))):
        raise ValueError('invalid evidence')
    margin=(a-b)/2
    return dict(first=int(a>0),second=int(b<0),margin=margin,
                consensus=int(a>0) if a*b<0 else None,
                balanced=int(margin>0) if abs(margin)>=.5 else None)


def run(model,folder,dest,spec):
    import torch
    from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
    torch.set_num_threads(3)
    proc=AutoProcessor.from_pretrained(model,local_files_only=True)
    net=Qwen2_5_VLForConditionalGeneration.from_pretrained(
        model,dtype=torch.bfloat16,attn_implementation='sdpa',local_files_only=True).eval()
    ids=[proc.tokenizer.encode(k,add_special_tokens=False) for k in 'AB']
    if any(len(k)!=1 for k in ids):raise ValueError('multi-token choices')
    with dest.open('x') as f,torch.inference_mode():
        for i,j,im,lines in cases(folder,spec):
            question=PROMPT.format(*lines)
            reverse=question.replace('A =','TEMP =').replace('B =','A =').replace('TEMP =','B =')
            evidence=[]
            for prompt in [question,reverse]:
                start=perf_counter()
                content=[dict(type='image'),dict(type='text',text=prompt)]
                text=proc.apply_chat_template([dict(role='user',content=content)],tokenize=False,add_generation_prompt=True)
                data=proc(text=[text],images=[im],return_tensors='pt')
                z=net(**data,logits_to_keep=1,use_cache=False).logits[0,-1].float()
                a,b=(float(z[k[0]]) for k in ids)
                evidence.append(dict(a=a,b=b,top=proc.decode([z.argmax().item()]),
                    digest=sha256(im.tobytes()+prompt.encode()).hexdigest(),ms=round(1000*(perf_counter()-start),2)))
            print(json.dumps(dict(packet=i,right=j,evidence=evidence,
                **decide(*(r['a']-r['b'] for r in evidence)))),file=f,flush=True)


if __name__=='__main__':
    import importlib
    run(*map(Path,sys.argv[2:]),importlib.import_module('stage'+sys.argv[1]+'.plan'))
