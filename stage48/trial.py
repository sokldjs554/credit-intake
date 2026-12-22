import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter
from .pipeline import intake,parse
from .packets import packets

class Vision:
    def __init__(self,path):
        from stage45.reader import Reader
        import torch,transformers
        torch.set_num_threads(3)
        for k,digest in enumerate(['41a8895c164b4d32bae6b302f4603fcbc1797f32dafa45c7e9bcda23c6755df8',
                                   '365531ff8752420e89dee707b79d021fb2d6e25abafe486f080555a4fe6972e4'],1):
            with (path/f'model-0000{k}-of-00002.safetensors').open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=digest:
                    raise ValueError('model weights')
        self.engine=Reader(path)
        print(torch.__version__,transformers.__version__,flush=True)

    def read(self,image):
        import torch
        start=perf_counter()
        proc=self.engine.processor
        prompt=('Read the three amounts in the image from top to bottom. Preserve every digit '
                'and decimal point. Omit thousands separators. For a blank row use NA. '
                'Output exactly three values separated by spaces, no explanation.')
        chat=[dict(role='user',content=[dict(type='image'),dict(type='text',text=prompt)])]
        text=proc.apply_chat_template(chat,tokenize=False,add_generation_prompt=True)
        batch=proc(text=[text],images=[image],return_tensors='pt')
        with torch.inference_mode():
            out=self.engine.model.generate(**batch,max_new_tokens=33,do_sample=False)
        tokens=out[0,len(batch.input_ids[0]):]
        raw=proc.decode(tokens,skip_special_tokens=True)
        parts=raw.split()
        return dict(values=[parse(x) for x in parts] if len(parts)==3 else [None]*3,
                    tokens=len(tokens),ms=round((perf_counter()-start)*1000,2))

def run(args):
    engine=Vision(args.model) if args.model else None
    modes=['select','all'] if engine else ['ocr']
    with args.output.open('x') as out:
        for i,data in packets(args.cache):
            for mode in modes:
                for mask in ([False,True] if i==1 else [False]):
                    row=intake(data,mode,engine,mask)
                    print(json.dumps(dict(packet=i,mode=mode,masked=mask,**row)),file=out,flush=True)
                    print(i,mode,mask,row['ms'],len(row['documents']),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--model',type=Path)
    run(p.parse_args())
