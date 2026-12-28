"""Read PDFs locally. Only boundary decisions and a PDF digest leave this process."""
import argparse, hashlib, json, os, re, sys
from pathlib import Path
from time import perf_counter
import fitz
import torch
from torch import nn
from torch.nn.functional import normalize
from stage115.vision import render
from stage120.cache_vlm import PROMPT
from stage120.lora import Adapter
from stage121.vlm import resolve
WEIGHTS = Path(__file__).resolve().parents[1]/'records/120'
REVISION = '66285546d2b821cf421d4f5eb2576359d3770cd3'
VERSION = 'qwen25-3b-121-v1'


class Reader:
    def __init__(self, model=None):
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        torch.set_num_threads(2)
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.dtype = torch.float16 if self.device=='cuda' else torch.bfloat16
        if not model:
            from huggingface_hub import snapshot_download
            model = snapshot_download('Qwen/Qwen2.5-VL-3B-Instruct', revision=REVISION,
                                      allow_patterns=['*.json','*.safetensors','*.txt','*.jinja'])
        self.processor = AutoProcessor.from_pretrained(model, local_files_only=True)
        self.net = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            model, local_files_only=True, dtype=self.dtype, attn_implementation='sdpa'
        ).eval().to(self.device)
        if self.device=='cpu':
            # AVX2 hosts emulate BF16 GEMM very slowly. Keep BF16 storage and activations.
            from types import MethodType
            def linear(layer,x):
                return torch.nn.functional.linear(x.float(),layer.weight.float(),
                       None if layer.bias is None else layer.bias.float()).to(x.dtype)
            for module in self.net.modules():
                if isinstance(module,nn.Linear): module.forward=MethodType(linear,module)
        self.ids = [self.processor.tokenizer.encode(c,add_special_tokens=False)[0] for c in 'AB']
        self.adapter = Adapter().eval()
        self.adapter.load_state_dict(torch.load(WEIGHTS/'adapter.pt',map_location='cpu',weights_only=True))
        self.probe = torch.load(WEIGHTS/'probe.pt',map_location='cpu',weights_only=True)

    @torch.inference_mode()
    def pair(self, doc, right):
        start = perf_counter()
        image, lines = render(doc,right)
        prompts = []
        for a,b in ('AB','BA'):
            content = [dict(type='image'),dict(type='text',text=PROMPT.format(a,b,*lines))]
            prompts.append(self.processor.apply_chat_template([dict(role='user',content=content)],
                            tokenize=False,add_generation_prompt=True))
        data = self.processor(text=prompts, images=[image,image],padding=True,return_tensors='pt')
        if not data.attention_mask[:,-1].all(): raise ValueError('padding')
        # Run the complete base model once. Replay only the last token with the trained adapter.
        lang = self.net.model.language_model
        tmp = {}
        def capture(key):
            def hook(module,inputs):
                tmp[key]=inputs[0][:,-1].clone()
            return hook
        def projected(module,inputs,out):
            tmp['projected']=out[:,-1].clone()
        block = lang.layers[-1]
        last = block.mlp.down_proj
        hooks = [last.register_forward_pre_hook(capture('mlp')),last.register_forward_hook(projected),
                 block.post_attention_layernorm.register_forward_pre_hook(capture('residual')),
                 lang.norm.register_forward_pre_hook(capture('base'))]
        try:
            original = self.net(**data.to(self.device),use_cache=False,logits_to_keep=1).logits[:,-1]
        finally:
            for hook in hooks: hook.remove()
        def decode(h):
            logits = self.net.lm_head(lang.norm(h))
            return ['AB'[self.ids.index(t)] if t in self.ids else 'other' for t in logits.argmax(1).tolist()]
        if not torch.equal(tmp['base'],tmp['residual']+tmp['projected']):
            raise RuntimeError('residual mismatch')
        if self.device=='cpu' and self.net.lm_head(lang.norm(tmp['base'])).argmax(1).tolist()!=original.argmax(1).tolist():
            raise RuntimeError('decoder mismatch')
        delta = self.adapter(tmp['mlp'].float().cpu()).to(tmp['base'])
        row = dict(right=right,adapted_top=decode(tmp['residual']+(tmp['projected']+delta)),
                   ridge=(normalize(tmp['base'].float().cpu()-self.probe['mean']) @ self.probe['w']).tolist())
        row.update(decision=resolve(row),ms=round((perf_counter()-start)*1000,2))
        return row

    def run(self, raw):
        if len(raw)>25*1024**2: raise ValueError('25 MiB limit')
        with fitz.open(stream=raw,filetype='pdf') as doc:
            if doc.needs_pass or not 1<=len(doc)<=20: raise ValueError('invalid PDF')
            rows=[]
            for right in range(2,len(doc)+1):
                if any(max(p.rect.width,p.rect.height)>6000 for p in (doc[right-2],doc[right-1])):
                    raise ValueError('page dimensions')
                rows.append(self.pair(doc,right))
                print(right,len(doc),rows[-1]['ms'],flush=True)
            return dict(version=VERSION,revision=REVISION,device=self.device,precision=str(self.dtype),
                        pages=len(doc),sha256=hashlib.sha256(raw).hexdigest(),rows=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path,nargs='+')
    parser.add_argument('--model')
    parser.add_argument('--out',type=Path,default=Path('.'))
    args=parser.parse_args()
    reader=Reader(args.model)
    args.out.mkdir(exist_ok=True,parents=True)
    for pdf in args.pdf:
        result=reader.run(pdf.read_bytes())
        (args.out/(pdf.stem+'.vlm.json')).write_text(json.dumps(result,indent=2,allow_nan=False))
