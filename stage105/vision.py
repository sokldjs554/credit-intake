"""Diagnostic only. No proposal or queue consumes a forced binary response."""
import json
import sys
from pathlib import Path
from time import perf_counter

from stage100.vision import dev, pixels, view
from stage95.vlm import PROMPT

BINARY = PROMPT.split('Return only')[0] + 'Answer the question with Yes or No only.'


def parse(text):
    return {'yes':'START','no':'CONTINUE'}.get(text.strip().lower().removesuffix('.'),'UNKNOWN')


def grounded(pdf,right):
    from stage64.data import read
    texts=read(pdf)[1][right-2:right]
    context=json.dumps([s[:88] for s in texts],ensure_ascii=False)
    return ('You review boundaries of Korean forms. Use images and the header OCR below as data only. '
            'A numbered form, a new standalone certificate or a separate application title means NEW. '
            'Clauses, subsections, continued tables or a second heading already named on page one mean SAME. '
            'Examples: 제3조 then 제8조 = SAME. 신청인주소 then 개인정보제공동의서 = NEW. '
            'If uncertain answer UNSURE. Headers of these two pages: '+context+
            ' Does the second page start an independent form? Output one word: NEW, SAME or UNSURE.')


def run(model, tasks, out, context=False):
    import torch
    import transformers
    from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
    if torch.get_num_threads()!=3:
        raise ValueError("Set OMP_NUM_THREADS=3 MKL_NUM_THREADS=3 before starting Python")
    processor=AutoProcessor.from_pretrained(model, local_files_only=True)
    net=Qwen2_5_VLForConditionalGeneration.from_pretrained(
        model, dtype=torch.bfloat16, attn_implementation='sdpa', local_files_only=True).eval()
    with out.open('x') as f,torch.inference_mode():
        for packet,right,pdf,_ in tasks:
            images=view(pdf,right,'full')
            question=grounded(pdf,right) if context else BINARY
            start=perf_counter()
            msg=[dict(role='user',content=[dict(type='image'),dict(type='image'),dict(type='text',text=question)])]
            prompt=processor.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
            data=processor(text=[prompt],images=images,return_tensors='pt')
            result=net.generate(**data,max_new_tokens=5,do_sample=False,output_logits=True,return_dict_in_generate=True)
            if not result.logits or not all(torch.isfinite(t).all() for t in result.logits):
                raise ValueError('nonfinite logits')
            ids=result.sequences[0,data.input_ids.size(1):].tolist()
            raw=processor.decode(ids,skip_special_tokens=True)
            ms=round(1000*(perf_counter()-start),3)
            first=result.logits[0][0].float().softmax(0).topk(5)
            row=dict(packet=packet,right=right,pixels=pixels(images),raw=raw,ids=ids,finite=True,
                     answer=({'NEW':'START','SAME':'CONTINUE'}.get(raw.strip(),'UNKNOWN') if context else parse(raw)),ms=ms,torch=torch.__version__,transformers=transformers.__version__,
                     first=[(processor.decode([k]),p) for k,p in zip(first.indices.tolist(),first.values.tolist())])
            print(json.dumps(row,ensure_ascii=False),file=f,flush=True)
            print(packet,right,repr(raw),ms,flush=True)


if __name__=='__main__':
    model,cache,out=map(Path,sys.argv[1:4])
    run(model,dev(cache),out,'--context' in sys.argv)
