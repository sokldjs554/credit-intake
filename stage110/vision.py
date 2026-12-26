"""First token polarity probe. No VLM output enters the safety queue."""
from pathlib import Path
import sys
import json
from time import perf_counter
from stage105.vision import BINARY, pixels, view

REVERSE=BINARY.replace('the first page of a separate form','a continuation of the same form as page 1')


def tasks(folder,external):
    import fitz
    from stage81.bench import inputs
    if external:
        from .plan import jobs
    else:
        from stage105.plan import jobs
    for v,i,s,g in jobs():
        if v!='original':
            break
        pdf,_=inputs(s,g,folder,v)
        with fitz.open(stream=pdf,filetype='pdf') as doc:
            for p in sorted({2,len(doc)}):
                yield i,p,pdf


def run(model,cache,out,external):
    import torch
    from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
    if torch.get_num_threads()!=3:
        raise ValueError('expected three CPU threads')
    proc=AutoProcessor.from_pretrained(model,local_files_only=True)
    net=Qwen2_5_VLForConditionalGeneration.from_pretrained(
        model,dtype=torch.bfloat16,attn_implementation='sdpa',local_files_only=True).eval()
    modes=['forward','reverse'] if external else ['reverse']
    with out.open('x') as f,torch.inference_mode():
        for packet,right,pdf in tasks(cache,external):
            images=view(pdf,right,'full')
            for mode in modes:
                start=perf_counter()
                question=BINARY if mode=='forward' else REVERSE
                msg=[dict(role='user',content=[dict(type='image'),dict(type='image'),dict(type='text',text=question)])]
                text=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
                data=proc(text=[text],images=images,return_tensors='pt')
                answer=net.generate(**data,max_new_tokens=1,do_sample=False,output_logits=True,return_dict_in_generate=True)
                logits=answer.logits[0][0].float()
                if not torch.isfinite(logits).all():
                    raise ValueError('nonfinite logits')
                first=logits.softmax(0).topk(5)
                row=dict(packet=packet,right=right,mode=mode,pixels=pixels(images),
                    raw=proc.decode([answer.sequences[0,-1].item()]),finite=True,
                    first=[(proc.decode([k]),p) for k,p in zip(first.indices.tolist(),first.values.tolist())],
                    ms=round(1000*(perf_counter()-start),3))
                print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
                print(packet,right,mode,row['raw'],row['ms'],flush=True)

if __name__=='__main__':
    if sys.argv[1] not in ('dev','external'):
        raise ValueError('dev or external')
    run(*map(Path,sys.argv[2:]),external=sys.argv[1]=='external')
