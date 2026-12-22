# 40.2 · 기존 vLLM 마지막 셀 아래에서 실행. 모델/가상환경 캐시 유지.
import sys, os, subprocess, json, hashlib, re, tempfile, time, shutil, urllib.request
from pathlib import Path
def retry402():
    if not all(k in globals() for k in ('scratch','py','env','work')) or globals().get('name')!='vllm':
        print('기존 vLLM 세션 변수가 없습니다. 40.2 노트북에서 Run All을 실행하세요.')
        return
    wd=Path(scratch)
    src=wd/'vlm40.py'
    if not (src.is_file() and Path(py).is_file()):
        print('실행 파일을 찾지 못했습니다. 40.2 노트북의 첫 셀부터 실행하세요.')
        return
    if hashlib.sha256(src.read_bytes()).hexdigest()!='bd94a044ae2cc2dc4dc2dcb0f03a562973c8e4bcdedf0d3787b8537a30d4f12d':
        print('기존 실행 파일이 달라 중단합니다. 40.2 노트북을 사용하세요.')
        return
    log=Path(work)/'vllm40-diagnostic.txt'
    target=Path(work)/'vllm40-user.json'
    cfg=env.copy()
    cfg.update(PYTHONUNBUFFERED='1',HF_HUB_DOWNLOAD_TIMEOUT='120',HF_HUB_ETAG_TIMEOUT='30',
               HF_HUB_DISABLE_PROGRESS_BARS='1',VLLM_USE_V1='0',VLLM_WORKER_MULTIPROC_METHOD='spawn')
    def clean(s):
        s=re.sub(r'https?://\S+','[URL]',s)
        s=re.sub(r'(?i)(?:bearer\s+|hf_|sk-)[\w.=-]+','[secret]',s)
        s=re.sub(r'(?i)((?:token|password|authorization|api[_-]?key)\s*[:=]\s*)[^,\s]+',r'\1[secret]',s)
        return s.replace(str(wd),'[runtime]').replace(str(Path.home())+'/','[home]/').strip()[:1100]
    def note(s):
        s=clean(str(s))
        if not s:return
        with log.open('a',encoding='utf-8') as handle:print(s,file=handle)
        print(s,flush=True)
    log.write_text('40.2 | synthetic | kernel '+sys.version.split()[0]+'\n',encoding='utf-8')
    def invoke(args):
        with subprocess.Popen([str(t) for t in args],cwd=wd,env=cfg,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              text=True,errors='replace',bufsize=1) as proc:
            for line in proc.stdout:note(line)
            code=proc.wait()
        if code:raise RuntimeError('exit '+str(code))
    try:
        note('[1/5] Python · CUDA')
        invoke([py,'-u','-c',"""import torch,sys,vllm,shutil
print(sys.version.split()[0],torch.__version__,vllm.__version__,torch.version.cuda)
if not torch.cuda.is_available(): raise RuntimeError('CUDA unavailable. Enable GPU T4 in Kaggle.')
print(torch.cuda.get_device_name(0),'free MiB',torch.cuda.mem_get_info()[0]//1048576)
print('free disk MiB',shutil.disk_usage('.').free//1048576)
import vllm._C
from vllm import LLM, SamplingParams"""])
        note('[2/5] Python 3.11 개발 헤더 확인')
        inc=wd/'dev402/usr/include'
        if not (inc/'python3.11/Python.h').exists():
            urls=['https://'+h+'/debian/pool/main/p/python3.11/libpython3.11-dev_3.11.2-6+deb12u8_amd64.deb' for h in ('deb.debian.org','ftp.debian.org')]
            urls.append('https://snapshot.debian.org/file/ff6ab00fb67ee8f9e95bf3a0ca175eb556dd520a')
            for u in urls:
                try:
                    with urllib.request.urlopen(u,timeout=16) as f:data=f.read(5_000_000)
                    if hashlib.sha256(data).hexdigest()!='01a8eddeb8505bb6e2c01209cda66b41fb5ebeaa64e69d0e25f7131915f1cd32':
                        raise ValueError('SHA-256 mismatch')
                    deb=wd/'dev402.deb'
                    deb.write_bytes(data)
                    invoke(['dpkg-deb','-x',deb,wd/'dev402'])
                    break
                except (OSError,ValueError) as exc:note('헤더 확인 '+type(exc).__name__)
            else:note('헤더 설치 생략 · GPU 컴파일이 필요할 때 실패할 수 있습니다.')
        cfg['CPATH']=os.pathsep.join(filter(None,[str(inc/'python3.11'),str(inc),cfg.get('CPATH')]))
        if (inc/'python3.11/Python.h').exists() and shutil.which('cc'):
            (wd/'headers402.c').write_text('#include <Python.h>\n')
            invoke(['cc','-fsyntax-only','headers402.c'])
        note('[3/5] Qwen 가중치 확인 · 캐시 우선 · 새로 받으면 약 7.51 GB')
        child=wd/'run402.py'
        child.write_text("""from pathlib import Path
import sys,hashlib,os
from huggingface_hub import hf_hub_download
from vlm40 import run,REV
repo='Qwen/Qwen2.5-VL-3B-Instruct'
parts={'model-00001-of-00002.safetensors':(3982649232,'41a8895c164b4d32bae6b302f4603fcbc1797f32dafa45c7e9bcda23c6755df8'),
       'model-00002-of-00002.safetensors':(3526688744,'365531ff8752420e89dee707b79d021fb2d6e25abafe486f080555a4fe6972e4')}
def main():
    root=None
    for key in ['config.json','preprocessor_config.json','generation_config.json','chat_template.json','tokenizer_config.json','tokenizer.json','vocab.json','merges.txt','model.safetensors.index.json',*parts]:
        args=dict(repo_id=repo,filename=key,revision=REV)
        try:file=Path(hf_hub_download(**args,local_files_only=True))
        except FileNotFoundError:
            print('downloading',key,flush=True)
            file=Path(hf_hub_download(**args))
        if root is None:root=file.parent
        if file.parent!=root:raise ValueError('different snapshots')
        if key in parts:
            size,digest=parts[key]
            if file.stat().st_size!=size:raise ValueError(key+' size mismatch')
            with file.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError(key+' SHA-256 mismatch')
        print('OK',key,flush=True)
    os.environ['HF_HUB_OFFLINE']='1'
    print('[4/5] vLLM init · FP16 · GPU',flush=True)
    run(str(root),'gpu',Path(sys.argv[1]))
if __name__=='__main__':main()
""",encoding='utf-8')
        tmp=wd/('attempt-'+str(time.time_ns())+'.json')
        invoke([py,'-u',child,tmp])
        note('[5/5] 새 결과 검산')
        report=json.loads(tmp.read_text())
        rows=[x for x in report['rows'] if not x['warmup']]
        if not (report['synthetic'] and report['device']!='cpu' and report['n']==len(rows)==6 and
                [x['case'] for x in rows]==['H07','N01','N05']*2 and report['correct']==sum(x['correct'] for x in rows)):
            raise ValueError('invalid report')
        report.update(notebook='40.2',kernel=sys.version.split()[0],python=subprocess.check_output([str(py),'-V'],env=cfg,text=True).strip(),
                     revision='66285546d2b821cf421d4f5eb2576359d3770cd3',weights_verified=True)
        staging=target.with_suffix('.json.tmp')
        staging.write_text(json.dumps(report,indent=2))
        staging.replace(target)
        note(f"정답 {report['correct']} / 6 · p50 {report['p50_ms']:.2f} ms")
        print('저장 완료',target)
        return True
    except Exception as exc:
        note('중단 · '+type(exc).__name__+' · '+str(exc))
        print('새 결과 없음 · 기존 결과 사용 금지 · 진단 파일',log)
        return False
credit402_ok=retry402()
