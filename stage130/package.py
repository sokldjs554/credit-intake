"""Package an offline-capable companion and a single notebook with the same checkpoint."""
import ast,base64,hashlib,io,json,sys,zipfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def select(module,keys):
    code=(ROOT/module).read_text()
    return '\n\n'.join(ast.get_source_segment(code,node) for node in ast.parse(code).body
                        if getattr(node,'name',None) in keys or
                        isinstance(node,ast.Assign) and getattr(node.targets[0],'id','') in keys)

def standalone():
    script=(HERE/'runner.py').read_text()
    core='\n\n'.join(['from math import isfinite',select('stage115/vision.py',['render']),
                      select('stage120/cache_vlm.py',['PROMPT']),select('stage120/lora.py',['Adapter']),
                      select('stage120/vlm.py',['decide']),select('stage121/vlm.py',['resolve','THRESHOLD'])])
    script=script[:script.index('from stage115')] + core + '\nWEIGHTS=Path(__file__).resolve().parent\n'+script[script.index('REVISION ='):]
    for file in ['adapter.pt','probe.pt']:
        sha=hashlib.sha256((ROOT/'records/120'/file).read_bytes()).hexdigest()
        script=script.replace('        self.adapter = Adapter()',f"""        if hashlib.sha256((WEIGHTS/'{file}').read_bytes()).hexdigest()!='{sha}':
            raise ValueError('checkpoint mismatch')
        self.adapter = Adapter()""")
    compile(script,'runner.py','exec')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('runner.py',script)
        for file in ['adapter.pt','probe.pt']:z.write(ROOT/'records/120'/file,file)
    return buf.getvalue()

def notebook(code):
    cells=[]
    def cell(kind,text):
        extras=dict(outputs=[],execution_count=None) if kind=='code' else {}
        cells.append(dict(cell_type=kind,metadata={},source=text.splitlines(keepends=True),id='step'+str(len(cells)),**extras))
    cell('markdown',"""# 기업여신 · Qwen 경계 판독
Kaggle에서 GPU T4와 Internet을 켜고 공개 가능한 PDF 한 개만 비공개 입력 데이터로 추가하세요. 민감한 금융 서류는 PC 키트를 쓰세요. 여러 PDF를 추가한 경우 첫 셀의 PDF_PATH를 지정하세요. 모델은 Qwen2.5-VL-3B-Instruct이며 Qwen Research License를 확인하세요. 약 7.1 GiB를 처음 내려받습니다. 아래 두 셀을 순서대로 실행하세요.""")
    cell('code',"""PDF_PATH = ''  # 여러 파일이 있는 경우 /kaggle/input/.../이름.pdf
from pathlib import Path
import os, sys, base64, zipfile, io, subprocess, tempfile, torch, json, hashlib
assert torch.cuda.is_available(), 'GPU T4를 켜세요.'
paths=[Path(PDF_PATH)] if PDF_PATH else [p for p in Path('/kaggle/input').rglob('*') if p.suffix.lower()=='.pdf' and p.is_file()]
assert len(paths)==1 and paths[0].is_file(), '공개 PDF 한 개를 추가하거나 PDF_PATH를 지정하세요.'
src=paths[0]
assert 0<src.stat().st_size<=25*1024**2
job=Path(tempfile.mkdtemp(prefix='credit-vlm-'))
target=Path('/kaggle/working')/(job.name+'.json')
# Install in an isolated directory; preserve the Kaggle CUDA torch/torchvision build.
subprocess.run([sys.executable,'-m','pip','install','--no-cache-dir','--target',str(job/'libs'),'--no-deps',
 'transformers==4.57.6','huggingface-hub==0.36.2','tokenizers==0.22.1','safetensors>=0.4.3','pymupdf==1.26.6','accelerate>=1.0,<2'],check=True)
env=dict(os.environ,PYTHONPATH=str(job/'libs')+os.pathsep+os.getenv('PYTHONPATH',''),CUDA_VISIBLE_DEVICES='0',
 HF_HUB_DISABLE_XET='1',HF_HUB_DISABLE_TELEMETRY='1',USE_TF='0',USE_FLAX='0')
print('GPU 준비 완료',torch.cuda.get_device_name(0))""")
    cell('code',"""bundle=base64.b64decode(
"""+'\n'.join("'"+code[k:k+112]+"'" for k in range(0,len(code),112))+"""
)
with zipfile.ZipFile(io.BytesIO(bundle)) as z:
    for n in ['runner.py','adapter.pt','probe.pt']:
        (job/n).write_bytes(z.read(n))
subprocess.run([sys.executable,'-u',str(job/'runner.py'),str(src),'--out',str(job)],env=env,check=True)
out=job/(src.stem+'.vlm.json')
d=json.loads(out.read_bytes())
assert d['sha256']==hashlib.sha256(src.read_bytes()).hexdigest() and d['device']=='cuda'
assert len(d['rows'])==d['pages']-1
target.write_bytes(out.read_bytes())
print('경계',len(d['rows']),'보류',sum(r['decision'] is None for r in d['rows']))
print('데모에서 같은 PDF를 열고 VLM 결과 연결을 누르세요.',target)
from IPython.display import FileLink,display
display(FileLink(target.name))
""")
    return json.dumps(dict(cells=cells,nbformat=4,nbformat_minor=5,metadata={'kernelspec':{'name':'python3','display_name':'Python 3','language':'python'}}),ensure_ascii=False)

def build(dist):
    bundle=standalone()
    with zipfile.ZipFile(dist/'ai/credit-gpu.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('credit-vlm.ipynb',notebook(base64.b64encode(bundle).decode()))
    with zipfile.ZipFile(dist/'ai/credit-local.zip','w',zipfile.ZIP_DEFLATED) as z:
        with zipfile.ZipFile(io.BytesIO(bundle)) as inner:
            for file in inner.namelist():z.writestr(file,inner.read(file))
        for file in ['local.py','requirements.txt','START.md']:z.write(HERE/file,file)
        for file in ['review.html','reader.css','reader.js','models.js','workspace.js','example.json','understand.js','PretendardVariable.woff2','Pretendard-LICENSE.txt','sample.pdf']:
            if file=='review.html':
                html=(dist/file).read_text().replace('<a href="./" class="back">저장 예제</a>','')
                z.writestr('ui/'+file,html)
            else:z.write(dist/file,'ui/'+file)
        for folder in ['ai','reader']:
            for p in (dist/folder).rglob('*'):
                if p.is_file() and p.suffix not in ['.zip','.json','.md']:z.write(p,'ui/'+str(p.relative_to(dist)))

if __name__=='__main__':build(Path(sys.argv[1]))
