"""Qwen2.5-VL on three fixed synthetic company numbers. No file upload or external inference."""
from pathlib import Path
import argparse,json,time,statistics,os,hashlib
from PIL import Image
ROOT=Path(__file__).resolve().parent
REV='66285546d2b821cf421d4f5eb2576359d3770cd3'
PROMPT='<|im_start|>user\n<|vision_start|><|image_pad|><|vision_end|>\nRead the six-digit company number. Respond with digits only.<|im_end|>\n<|im_start|>assistant\n'
def run(model,mode,out):
    import vllm,torch
    from vllm import LLM,SamplingParams
    files=json.loads((ROOT/'samples.json').read_text())
    imgs={}
    for key in ['H07','N01','N05']:
        img=ROOT/(key+'.png')
        if hashlib.sha256(img.read_bytes()).hexdigest()!=files[key]['sha']:raise ValueError('image hash')
        with Image.open(img) as im:imgs[key]=im.convert('RGB')
    if mode=='gpu' and not torch.cuda.is_available():raise RuntimeError('Kaggle GPU and Internet required')
    params=dict(model=model,dtype='float16' if mode=='gpu' else 'bfloat16',max_model_len=512,
            max_num_seqs=1,enforce_eager=True,disable_log_stats=True,enable_prefix_caching=False,
            limit_mm_per_prompt={'image':1,'video':0},mm_processor_kwargs={'max_pixels':112896})
    if mode=='cpu':params.update(mm_processor_cache_gb=0,skip_mm_profiling=True)
    else:params.update(gpu_memory_utilization=.8,disable_mm_preprocessor_cache=True)
    if not Path(model).is_dir():params['revision']=REV
    start=time.perf_counter()
    engine=LLM(**params)
    report=dict(device=torch.cuda.get_device_name(0) if mode=='gpu' else 'cpu',torch=str(torch.__version__),
        vllm=vllm.__version__,model='Qwen2.5-VL-3B-Instruct',dtype=params['dtype'],synthetic=True,
        init_s=time.perf_counter()-start,rows=[],scope='generate, no load or crop')
    cfg=SamplingParams(temperature=0,max_tokens=12)
    for i,k in enumerate(['H07']+list(imgs)*2):
        req={'prompt':PROMPT,'multi_modal_data':{'image':imgs[k]}}
        t=time.perf_counter()
        a=engine.generate([req],cfg,use_tqdm=False)[0].outputs[0]
        dt=(time.perf_counter()-t)*1000
        rec=dict(case=k,warmup=i==0,correct=a.text.strip()==files[k]['answer'],tokens=len(a.token_ids),ms=dt)
        print(rec,flush=True)
        report['rows'].append(rec)
    runs=report['rows'][1:]
    report.update(correct=sum(v['correct'] for v in runs),n=len(runs),distinct=3,
                  p50_ms=statistics.median(v['ms'] for v in runs))
    out.write_text(json.dumps(report,indent=2))
    print(report['correct'],'/ 6 (3 images x 2), p50 ms',report['p50_ms'])
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--model',default='Qwen/Qwen2.5-VL-3B-Instruct')
    cli.add_argument('--mode',choices=['cpu','gpu'],default='gpu')
    cli.add_argument('--out',type=Path,default=Path('vllm40.json'))
    opt=cli.parse_args()
    run(opt.model,opt.mode,opt.out)
