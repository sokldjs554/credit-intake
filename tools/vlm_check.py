"""Offline vLLM multimodal recheck of synthetic company ID cells. No auto-registration."""
import argparse,json,time,statistics,hashlib,os
from pathlib import Path
from contextlib import closing
import pypdfium2 as pdfium

def run(args):
    import vllm,torch
    from vllm import LLM,SamplingParams
    keys=['H07','N01','N05']
    images={}
    for key in keys:
        with closing(pdfium.PdfDocument(args.samples/key/'input.pdf')) as pdf:
            with closing(pdf[0]) as pg,closing(pg.render(scale=3)) as bmp:
                images[key]=bmp.to_pil().convert('RGB').crop((56,519,945,632)).resize((672,84))
    start=time.monotonic()
    engine=LLM(model=args.model,dtype='bfloat16',max_model_len=512,max_num_seqs=1,
        enforce_eager=True,disable_log_stats=True,enable_prefix_caching=False,mm_processor_cache_gb=0,
        limit_mm_per_prompt={'image':1,'video':0},mm_processor_kwargs={'max_pixels':112896},
        skip_mm_profiling=True)
    prompt='<|im_start|>user\n<|vision_start|><|image_pad|><|vision_end|>\nRead the six-digit company number. Respond with digits only.<|im_end|>\n<|im_start|>assistant\n'
    cfg=SamplingParams(temperature=0,max_tokens=12)
    info=dict(model='Qwen2.5-VL-3B-Instruct',vllm=vllm.__version__,torch=torch.__version__,
              cuda_available=torch.cuda.is_available(),init_s=round(time.monotonic()-start,2),prompt=prompt,rows=[])
    for key in ['H07']+keys*2:
        request={'prompt':prompt,'multi_modal_data':{'image':images[key]}}
        t=time.monotonic()
        out=engine.generate([request],cfg,use_tqdm=False)[0].outputs[0]
        ms=round((time.monotonic()-t)*1000,2)
        info['rows'].append(dict(case=key,warmup=not info['rows'],raw=out.text,ms=ms,tokens=len(out.token_ids)))
        args.out.write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')
        print(info['rows'][-1],flush=True)
    gold={}
    for loc in [Path('records/21'),Path('records/21/number')]:
        gold.update({r['key']:r['number'] for r in json.loads((loc/'manifest.json').read_text())['cases']})
    info['median_ms']=statistics.median(r['ms'] for r in info['rows'][1:])
    info['both_correct']={k:all(r['raw'].strip()==gold[k] for r in info['rows'][1:] if r['case']==k) for k in keys}
    if Path(args.model).is_dir():
        info['weights']={p.name:hashlib.file_digest(p.open('rb'),'sha256').hexdigest() for p in Path(args.model).glob('*.safetensors')}
    args.out.write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model')
    p.add_argument('samples',type=Path)
    p.add_argument('out',type=Path)
    run(p.parse_args())
