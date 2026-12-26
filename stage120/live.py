"""Independent check of cached projection math on an actual adapted Qwen pass."""
import json,sys
from pathlib import Path
import torch
from .cache_vlm import samples
from .lora import Adapter


@torch.no_grad()
def verify(model,folder,dest):
    from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
    torch.set_num_threads(2)
    proc=AutoProcessor.from_pretrained(model,local_files_only=True)
    net=Qwen2_5_VLForConditionalGeneration.from_pretrained(model,dtype=torch.bfloat16,
        attn_implementation='sdpa',local_files_only=True).eval()
    adapter=Adapter().eval()
    adapter.load_state_dict(torch.load(dest/'adapter.pt',weights_only=True,map_location='cpu'))
    packet,right,img,prompts=next(samples(folder,'120'))
    queries=[]
    for text in prompts:
        content=[dict(type='image'),dict(type='text',text=text)]
        queries.append(proc.apply_chat_template([dict(role='user',content=content)],tokenize=False,add_generation_prompt=True))
    inputs=proc(text=queries,images=[img,img],padding=True,return_tensors='pt')
    def add(module,inputs,output):
        return output+adapter(inputs[0].float()).to(output.dtype)
    hook=net.model.language_model.layers[-1].mlp.down_proj.register_forward_hook(add)
    try:
        z=net(**inputs,logits_to_keep=1,use_cache=False).logits[:,-1].float()
    finally:hook.remove()
    ids=[proc.tokenizer.encode(t,add_special_tokens=False)[0] for t in 'AB']
    top=['AB'[ids.index(t)] if t in ids else 'other' for t in z.argmax(1).tolist()]
    row=json.loads((dest/'vlm.json').read_bytes())['120']['rows'][0]
    if (packet,right)!=(row['packet'],row['right']) or top!=row['adapted_top'] or z[:,ids].tolist()!=row['adapted_bf16']:
        raise ValueError('adapter drift')
    print(json.dumps(dict(packet=packet,right=right,top=top,scores=z[:,ids].tolist(),match=True)))


if __name__=='__main__':
    verify(*map(Path,sys.argv[1:]))
