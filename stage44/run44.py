"""Run the approved local FP32 model on the four frozen mock documents."""
import json
import os
import sys
import tempfile
import time
import traceback
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from statistics import median
from time import perf_counter

from proof44 import enforce
from controls44 import controls

HERE = Path(__file__).resolve().parent
if not (HERE/"paired.py").is_file():
    sys.path.append(str(HERE.parent/"pdf421"))
FP32 = '765493bcb5ca34f43d48083eb487c63c2622ad075f88e3389ebff1e528f71023'
FIXTURE = '26066aab5ceccd615d650c193dea97d6303f5491aa72b0c5379f797a04a90f4d'
MANIFEST = '4e6ae32fcb84c30ac99e6b900295bf7bbbd74a79e8c54072386f1b902d523981'
# Reproduce the scripted operator action from 42.1 and 43. No automatic exclusion.
ACTIONS = {'H02': 4}


def checked(directory):
    manifest = directory/'SHA256SUMS'
    if not manifest.is_file() or sha256(manifest.read_bytes()).hexdigest()!=MANIFEST:
        return False
    for line in manifest.read_text(encoding='utf-8').splitlines():
        digest,name=line.split('  ',1)
        path=directory/name
        if not path.is_file() or sha256(path.read_bytes()).hexdigest()!=digest:
            return False
    return True


def find_kit():
    for root in HERE.parents[:4]:
        for suffix in ('credit42','credit42/credit42','run42/credit42'):
            path=root/suffix
            if checked(path):
                return path
    raise SystemExit('credit42 키트를 찾지 못했습니다. credit44 옆에 기존 credit42 폴더를 두세요.')


def find_model(root):
    options = sorted(root.glob('private-43-*/ocr-fp32.onnx'), reverse=True)
    for path in [*options,root/'ocr-fp32.onnx',HERE/'ocr-fp32.onnx']:
        if path.is_file() and path.stat().st_size==494891 and sha256(path.read_bytes()).hexdigest()==FP32:
            return path
    raise SystemExit('43.1 FP32 원본이 필요합니다. credit33-results의 private-43-… 안에 있는 ocr-fp32.onnx를 확인하세요. 40단계 모델은 사용할 수 없습니다.')


def forward(blob, expected):
    if sha256(blob).hexdigest()!=expected:
        raise ValueError('model fingerprint')
    import onnxruntime as ort
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=opts.inter_op_num_threads=1
    sess=ort.InferenceSession(blob,opts,providers=['CPUExecutionProvider'])
    return lambda x: sess.run(['logits'],{'ink':x})[0]


def old_gate(x):
    # Only the archived 43.1 cut=None branch. No logits or scores can pass this gate.
    d=x['adapted']
    for doc in x['docs']:
        for row in doc['rows']:
            e=row.get('crosscheck')
            if e and e['status']=='agree':
                e['status']='confidence_hold'
                row['value']=''
                d['issues'].append('confidence:'+row['id'])
                d.update(state='needs_review',fields={})


def decide(p, x, operator_page, previous):
    initial=x['adapted']['state']
    if previous:
        old_gate(x)
    if (operator_page and initial=='needs_review'
            and 'duplicate:application' in x['adapted']['issues']):
        try:
            p.server.validate_quarantine(x,operator_page,'모의 검수 · 타사 신청서')
        except ValueError:
            x['adapted'].update(state='needs_review',fields={})
            x['adapted']['issues'].append('quarantine_failed')
    proof=None if previous else enforce(x)
    return dict(initial=initial,proof=proof)


def evaluate(p,x,key,spec,meta):
    d=x['adapted']
    split=[list(span) for span in x['split']['spans']]==spec['spans']
    types=[doc['adapted']['joint'] for doc in x['docs']]==spec['types']
    ready=d['state']=='ready'
    exact=all(d['fields'].get(k)==spec[k] for k in ('number','name','amount')) if ready else None
    quarantined=bool(x.get('quarantine'))
    record=dict(key=key,result=x)
    writes=0
    repeat_ok=False
    passed=False
    if ready:
        # The mock writes depend on the decision. The answer key only scores the result.
        receipt=p.server.register(record)
        writes=receipt['rows']
        repeat_ok=writes==1 and p.server.register(record)['rows']==1
        passed=bool(key in ('H07','H02') and exact and split and types and repeat_ok
                    and quarantined==(key=='H02') and (key!='H02' or meta['initial']=='needs_review'))
    else:
        try:
            p.server.register(record)
        except ValueError as exc:
            if str(exc)!='review':
                raise
            passed=bool(split and ((key=='H06' and 'footer' in d['issues']) or
                         (key=='N05' and types and any(i.startswith('numeric:') for i in d['issues']))))
        else:
            raise RuntimeError('held packet registered')
    return dict(**meta,state=d['state'],issues=d['issues'],quarantined=quarantined,
                exact=exact,split=split,classes=types,rows=writes,repeat_ok=repeat_ok,passed=passed)


def execute(kit, path, *, surrogate=False):
    if not checked(kit):
        raise ValueError('kit')
    os.chdir(kit)
    sys.path.insert(0,str(kit))
    import torch, tesserocr, onnxruntime
    import paired as p
    torch.set_num_threads(1)
    if p.ASSETS!=kit/'pdf42':
        raise ValueError('kit location')
    expected=FIXTURE if surrogate else FP32
    reader=(forward(path.read_bytes(),expected),'synthetic' if surrogate else '43.1 FP32')
    cases=json.loads((p.ASSETS/'cases.json').read_bytes())
    head=p.document.DocumentHead()
    weights=json.loads((p.ASSETS/'heads.json').read_bytes())['adapted']
    head.load_state_dict({k:torch.tensor(v) for k,v in weights.items()})
    ctx=((p.session(False),p.session(True)),head.eval(),reader)
    rows=[]
    for i in (1,2):
        for key in p.NAMES:
            spec=cases[key]
            data=p.read_bytes(key+'.pdf',spec['sha256'])
            print('합성 PDF',i,'/ 2 ·',key,flush=True)
            start=perf_counter()
            x=p.analyze(data,*ctx)
            elapsed=1000*(perf_counter()-start)
            item=dict(repeat=i,key=key,analysis_ms=elapsed)
            for name in ('baseline','packet'):
                with tempfile.TemporaryDirectory() as tmp:
                    p.server.LEDGER=Path(tmp)
                    trial=deepcopy(x)
                    t=perf_counter()
                    meta=decide(p,trial,ACTIONS.get(key),name=='baseline')
                    item[name]=evaluate(p,trial,key,spec,meta)
                    item[name]['total_ms']=elapsed+1000*(perf_counter()-t)
                    if name=='packet' and key=='H07' and meta['proof']['eligible']:
                        item['controls']=controls(trial)
            rows.append(item)
    summary={}
    for name in ('baseline','packet'):
        runs=[v[name] for v in rows]
        summary[name]=dict(passed=sum(x['passed'] for x in runs),held=sum(x['state']!='ready' for x in runs),
                           writes=sum(x['rows'] for x in runs),
                           wrong_writes=sum(x['rows'] for x in runs if not x['passed']),
                           median_ms=median(x['total_ms'] for x in runs))
    probes=[v['controls'] for v in rows if 'controls' in v]
    safe=len(probes)==2 and all(len(v['blocked'])==12 and all(v['blocked'].values()) for v in probes)
    return dict(version='44.0',model_sha256=expected,surrogate=surrogate,synthetic_only=True,
                runtime=dict(tesseract=tesserocr.tesseract_version().splitlines()[0],ort=onnxruntime.__version__,
                             torch=str(torch.__version__),os=sys.platform),
                receiver='temporary-loopback',auto_registration=False,summary=summary,rows=rows,
                controls_pass=safe,regression_pass=safe and summary['packet']['passed']==8
                and summary['packet']['writes']==4 and summary['packet']['wrong_writes']==0,
                source={f.name:sha256(f.read_bytes()).hexdigest() for f in HERE.glob('*.py')})


def save(out,report,kit):
    from report44 import render, crops
    out.mkdir(exist_ok=True)
    name='comparison-44-'+str(time.time_ns())
    path=out/(name+'.json')
    with path.open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print('저장 완료',path.name,flush=True)
    try:
        (out/(name+'.html')).write_text(render(report,crops(kit,report)),encoding='utf-8')
    except Exception as exc:
        print('HTML 생성 실패 · JSON 저장 완료 ·',type(exc).__name__)


if __name__=='__main__':
    try:
        out=Path.home()/'credit33-results'
        kit=find_kit()
        path=find_model(out)
        print('43.1 FP32 지문 일치 · 새 학습 및 원본 선택 없음',flush=True)
        report=execute(kit,path)
        print('이전 기준',report['summary']['baseline']['passed'],'/ 8 · 서류 대조',report['summary']['packet']['passed'],'/ 8')
        print('결함 검사',report['controls_pass'],'· 회귀 통과',report['regression_pass'])
        save(out,report,kit)
    except Exception as exc:
        line=traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit(f'검사 중단 · {type(exc).__name__} · {line.name} · {line.lineno}')
