"""Rebuild the optional Kaggle GPU comparison, embedding no documents or labels."""
import json
from pathlib import Path
from .plan import spec, R
from .vlm import PROMPT, infer,pair
import inspect
def make():
    from nbformat.v4 import new_notebook,new_markdown_cell as md,new_code_cell as code
    from nbformat import writes,validate
    s=spec()
    refs=[]
    for row in map(json.loads,(R.parent/'93/vlm.jsonl').read_text().splitlines()):
        keys=s['packets'][row['packet']-1]
        pages=[n-1 for k in keys for n in range(s['docs'][k]['first'],s['docs'][k]['last']+1)]
        refs.append(dict(**s['sources'][s['docs'][keys[0]]['source']],packet=row['packet'],right=row['right'],
                         index=pages[row['right']-2:row['right']],pixels=row['pixels']))
    assert len(refs)==8
    book=new_notebook(cells=[
    md("""# 93 · 경계 재검토 / 선택 실행
새 Kaggle 비공개 세션에서 GPU T4와 Internet을 켠 뒤 순서대로 실행합니다. AI Hub 파일이나 개인 문서는 사용하지 않습니다. 공개 원본 이용 조건을 확인하세요. PDF와 모델은 실행 중에만 불러오며 원본을 노트북에 저장하지 않습니다. 원격 주소나 렌더링이 달라지면 중단합니다. 결과물은 gpu93-result.json 한 개입니다."""),
    code("""# 1 · 환경 준비
import sys, subprocess, tempfile, os
from pathlib import Path
import torch
assert torch.cuda.is_available(), 'GPU를 켜세요.'
print(torch.cuda.get_device_name(), torch.cuda.mem_get_info())
if torch.cuda.mem_get_info()[0]<10*1024**3: raise RuntimeError('비어 있는 새 GPU 세션이 필요합니다.')
work=Path(tempfile.mkdtemp())
os.environ['HF_HUB_DISABLE_XET']='1'
subprocess.run([sys.executable,'-m','pip','install','-q','--no-cache-dir','--target',str(work),'PyMuPDF==1.26.6','--no-deps'],check=True)
sys.path.insert(0,str(work))
import pymupdf as fitz
import requests,hashlib,json,time
from time import perf_counter
from PIL import Image
from transformers import AutoProcessor,Qwen2_5_VLForConditionalGeneration"""),
    code("""# 2 · 원본 지문과 양쪽 페이지 렌더링 확인
refs="""+repr(refs)+'''
'''+inspect.getsource(pair).replace('    import fitz','    import pymupdf as fitz')+'''
def fetch(row):
    with requests.get(row['url'],timeout=55,stream=True) as response:
        response.raise_for_status()
        pdf=response.raw.read(25000000,decode_content=True)
    if hashlib.sha256(pdf).hexdigest()!=row['sha256']:raise ValueError('source mismatch')
    with fitz.open(stream=pdf,filetype='pdf') as src,fitz.open() as dest:
        for i in row['index']:dest.insert_pdf(src,from_page=i,to_page=i)
        images=pair(dest.tobytes(),2)
    if hashlib.sha256(b''.join(im.tobytes() for im in images)).hexdigest()!=row['pixels']:
        raise ValueError('pixel mismatch')
    return images
items={}
for row in refs:
    try:items[row['packet']]=fetch(row)
    except Exception as e: print('확인 필요',row['packet'],type(e).__name__)
print('입력 검증',len(items),'/',len(refs))
assert items, '연결 및 원문 제공 상태를 확인하세요.' '''),
    code("""# 3 · 모델 준비, 최초 1회
name='Qwen/Qwen2.5-VL-3B-Instruct'
rev='66285546d2b821cf421d4f5eb2576359d3770cd3'
if 'model' not in globals():
    processor=AutoProcessor.from_pretrained(name,revision=rev)
    model=Qwen2_5_VLForConditionalGeneration.from_pretrained(name,revision=rev,torch_dtype=torch.float16,attn_implementation='sdpa').eval().to('cuda:0')
print('준비 완료')"""),
    code("# 4 · 추론 및 결과 저장\nPROMPT="+repr(PROMPT)+"\n"+inspect.getsource(infer)+'''
torch.cuda.synchronize()
infer(model,processor,next(iter(items.values())),'cuda:0')
torch.cuda.synchronize()
torch.cuda.reset_peak_memory_stats()
results=[]
for row in refs:
    if row['packet'] not in items:continue
    res=infer(model,processor,items[row['packet']],'cuda:0')
    results.append(dict(packet=row['packet'],right=row['right'],pixels=row['pixels'],**res))
out=Path('/kaggle/working/gpu93-result.json')
out.write_text(json.dumps(dict(device=torch.cuda.get_device_name(),revision=rev,torch=torch.__version__,peak=torch.cuda.max_memory_allocated(),complete=len(results)==len(refs),results=results),indent=2))
print(out,len(results),'/',len(refs),'원본은 공유하지 마세요.')''')])
    validate(book)
    for cell in book.cells:
        if cell.cell_type=='code':compile(cell.source,'cell','exec')
    dest=R.parent/'93/gpu93.ipynb'
    dest.write_text(writes(book))
if __name__=='__main__':make()
