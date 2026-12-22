"""Image-only VLM trial. Page numbers are supplied, answer boxes never enter inference."""
import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
from time import perf_counter

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
REV = '66285546d2b821cf421d4f5eb2576359d3770cd3'
FIELDS = {'group':'순영업수익, 이자이익, 비이자이익','bank':'영업수익, 이자수익, 영업비용'}
PROMPT = ('Read the first (leftmost) amount column in the top left Korean income table. '
          'Rows in order: {}. If a value is not visible, write NA. Never calculate, '
          'guess or copy another column. Output exactly three numbers without thousands '
          'commas, separated by spaces. Preserve decimals. No explanation.')

def parse(text):
    parts = [s.strip() for s in text.strip().split('|')] if '|' in text else text.split()
    if len(parts) != 3:
        return [None]*3
    return [s if re.fullmatch(r'[0-9]{1,8}(?:[.][0-9]{1,2})?', s) else None for s in parts]

def trial():
    tasks = []
    for stage, file, keys in [(23,'sheets',[f'b{i}' for i in range(10)]),
                              (25,'statements',[f'GS{i}' for i in range(8)])]:
        records = json.loads((ROOT/f'records/{stage}/{file}.json').read_text())
        for k in keys:
            row = next(x for x in records if x['key']==k)
            assert row['split'] in ('eval','evaluation')
            tasks.append((stage, row))
    assert len(set(r['sha256'] for _,r in tasks)) == 18
    return tasks

def view(image, scope, mode):
    if mode=='page':
        return image.resize((448,308),Image.Resampling.LANCZOS)
    if mode not in ('table','masked','repeat') or scope not in FIELDS:
        raise ValueError('view')
    im = image.copy()
    if mode=='masked':
        # Deliberately blank the entire data area, including all adjacent amounts.
        x = 172 if scope=='group' else 307
        ImageDraw.Draw(im).rectangle((x,0,im.width,im.height),fill='white')
    box,size = ((0,126,520,305),(504,168)) if scope=='group' else ((38,91,518,356),(448,252))
    return im.crop(box).resize(size,Image.Resampling.LANCZOS)

def raster(data, page):
    import fitz
    with fitz.open(stream=data,filetype='pdf') as pdf:
        pix = pdf[page-1].get_pixmap(matrix=fitz.Matrix(1.4,1.4),colorspace=fitz.csRGB)
        return Image.frombytes('RGB',(pix.width,pix.height),pix.samples)

class Reader:
    def __init__(self, path):
        import torch
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        self.processor = AutoProcessor.from_pretrained(path,local_files_only=True)
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            path,dtype=torch.bfloat16,attn_implementation='sdpa',local_files_only=True).eval()

    def read(self, image, scope):
        import torch
        start = perf_counter()
        prompt = PROMPT.format(FIELDS[scope])
        msg = [dict(role='user',content=[dict(type='image'),dict(type='text',text=prompt)])]
        text = self.processor.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
        inputs = self.processor(text=[text],images=[image],return_tensors='pt')
        with torch.inference_mode():
            out = self.model.generate(**inputs,max_new_tokens=26,do_sample=False)
        suffix = out[0,len(inputs.input_ids[0]):]
        raw = self.processor.decode(suffix,skip_special_tokens=True)
        return dict(raw=raw,values=parse(raw),ms=round(1000*(perf_counter()-start),2),
                    tokens=int(len(suffix)),image_size=list(image.size))

def modes(key):
    return ['page','table'] + (['masked'] if key in ('b0','b6','GS0','GS4') else []) + (
        ['repeat'] if key in ('b0','GS0') else [])

def run(args):
    import torch,transformers
    torch.set_num_threads(3)
    model=Path(args.model)
    for i,expected in enumerate(['41a8895c164b4d32bae6b302f4603fcbc1797f32dafa45c7e9bcda23c6755df8',
                                 '365531ff8752420e89dee707b79d021fb2d6e25abafe486f080555a4fe6972e4'],1):
        with (model/f'model-0000{i}-of-00002.safetensors').open('rb') as stream:
            if hashlib.file_digest(stream,'sha256').hexdigest()!=expected:
                raise ValueError('weight digest')
    engine=Reader(model)
    with Path(args.output).open('x',encoding='utf8') as f:
        for stage,row in trial():
            k=row['key']
            data=(Path(args.group if stage==23 else args.bank)/k).read_bytes()
            if hashlib.sha256(data).hexdigest()!=row['sha256']:
                raise ValueError('PDF digest')
            image=raster(data,row['page'])
            scope=row.get('scope','group')
            for mode in modes(k):
                result=engine.read(view(image,scope,mode),scope)
                result.update(key=k,mode=mode,scope=scope,revision=REV,
                              torch=torch.__version__,transformers=transformers.__version__)
                print(json.dumps(result,ensure_ascii=False),file=f,flush=True)
                print(k,mode,result['ms'],flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('model','group','bank','output'):
        parser.add_argument('--'+name,required=True)
    run(parser.parse_args())
