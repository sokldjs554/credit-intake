import torch,fitz,sys,json
from pathlib import Path
from stage100.vision import dev,view
from stage95.vlm import PROMPT
from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration
torch.set_num_threads(3)
model=sys.argv[1]
proc=AutoProcessor.from_pretrained(model,local_files_only=True)
net=Qwen2_5_VLForConditionalGeneration.from_pretrained(model,dtype=torch.bfloat16,attn_implementation='sdpa',local_files_only=True).eval()
_,r,pdf,_=next(dev(Path(sys.argv[2])))
for att,kind in [('sdpa','detail'),('sdpa','full'),('eager','detail')]:
 if att=='eager':net.set_attn_implementation('eager')
 imgs=view(pdf,r,kind)
 msg=[dict(role='user',content=[dict(type='image'),dict(type='image'),dict(type='text',text=PROMPT)])]
 text=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
 data=proc(text=[text],images=imgs,return_tensors='pt')
 with torch.inference_mode():
  logits=net(**data,logits_to_keep=1).logits[0,-1].float()
 print(json.dumps(dict(att=att,view=kind,finite=int(logits.isfinite().sum()),count=len(logits),top=proc.decode(logits.topk(3).indices) if logits.isfinite().all() else None,grid=data['image_grid_thw'].tolist())),flush=True)
