"""Stage 43 local Windows entry. No network or raw data output."""
from pathlib import Path
import os, sys, json, time, platform, traceback

HERE=Path(__file__).resolve().parent
if not (HERE/'replay.py').is_file():
    sys.path.append(str(HERE.parent/'pdf421'))
import replay


def checked_kit(base):
    k=replay.locate(base)
    sys.path.insert(0,str(k/'stage42'))
    return k


def error_info(exc):
    loc=traceback.extract_tb(exc.__traceback__)[-1]
    return dict(error=type(exc).__name__,function=loc.name,line=loc.lineno)


def do_pdf(kit,nets,rule,folder):
    try:
        import pdf43
        return dict(completed=True,**pdf43.run(kit,nets,rule))
    except Exception as exc:
        print('PDF 검사 중단 · 숫자 실험 결과 보존',error_info(exc),flush=True)
        return dict(completed=False,**error_info(exc))


def resume(root,kit,d,t,source):
    for folder in sorted(root.glob('private-43-*'),reverse=True):
        file=folder/'frozen.json'
        if file.is_file():
            break
    else:
        raise d.c.Stop('저장된 43단계 모델이 없습니다. START-43.cmd를 먼저 실행하세요.')
    state=json.loads(file.read_bytes())
    frozen=json.loads((root/'policy-43-v1.json').read_bytes())
    d.c.require(state['lock']==frozen and frozen['code']==source,'43단계 고정 지문 변경')
    for k,name in t.FILES.items():
        d.c.require(d.base.sha(folder/name)==state['files'][k]['sha256'],'저장 파일 변경')
    nets={'torch':d.base.load_model(d.base.AmountNet,folder/t.FILES['torch'],state['files']['torch']['sha256'])}
    d.c.require(d.eng.digest(nets['torch'].net)==frozen['weights'],'CNN 상태 변경')
    for k in ('fp32','int8'):
        nets[k]=d.eng.Runner(d.eng.session(folder/t.FILES[k]))
    pdf=do_pdf(kit,nets,frozen['rule'],folder)
    name='pdf-only-43-'+str(time.time_ns())
    d.job.save(root,name,dict(version='43.0',source=source,pdf=pdf,auto_registration=False))
    print('PDF 별도 결과',name+'.json',flush=True)


def compact_check(report):
    a=report['engines']['torch']
    return dict(raw_match=[a['raw'][k] for k in ('correct','wrong','hold','edits','chars')]==[2054,174,0,224,7264],
                fixed_match=[a['previous_fixed'][k] for k in ('correct','wrong','hold')]==[1676,10,542],
                budget_match=[a['previous_budget'][k] for k in ('correct','wrong','hold')]==[1609,7,612])


def run(base_dir,root,pdf_only=False):
    kit=checked_kit(base_dir)
    import inputs as d
    import compare43 as t
    t.torch.set_num_threads(1)
    d.job.cv2.setNumThreads(1)
    d.check_code()
    job=d.job
    files=sorted(HERE.glob('*.py'))+[HERE/'protocol.md']
    source=job.stable_digest({f.name:d.base.sha(f) for f in files})
    if pdf_only:
        return resume(root,kit,d,t,source)
    ref=d.base.reference(root)
    paths=d.base.locate(root,ref)
    if len(paths)!=3:
        from tkinter import Tk,filedialog
        ui=Tk()
        ui.withdraw()
        try:
            print('40단계 가중치 폴더 확인 필요 · ZIP 선택은 다음 단계입니다.',flush=True)
            where=filedialog.askdirectory(parent=ui,title='private-40 모델 폴더 선택')
        finally:
            ui.destroy()
        if where:
            paths.update(d.base.locate(Path(where),ref))
    d.c.require(len(paths)==3,'40단계 ocr.pt, vit.pt, ocr-fp32.onnx 지문 확인 필요')
    print('1/5 · 기초 모델 확인 완료 · 표본과 중복 확인',flush=True)
    batches,selection=d.collect(ref,root,source)
    uid=str(time.time_ns())
    folder=root/('private-43-'+uid)
    folder.mkdir(mode=0o700)
    result=dict(version='43.0',code=source,auto_registration=False,selection=selection,
                runtime=dict(os=platform.system(),python=platform.python_version(),torch=str(t.torch.__version__),
                             numpy=t.np.__version__,onnx=d.eng.onnx.__version__,ort=d.eng.ort.__version__,
                             opencv=d.job.cv2.__version__,threads=1,batch=1))
    def progress():
        job.save(folder,'progress',result)
    progress()
    print('2/5 · 42단계 재학습, 가중치 대조 및 저장',flush=True)
    model,train,result['training']=d.restore(ref,paths,root,batches)
    progress()
    nets,info=t.save_export(model,train,folder)
    result['conversion']=info
    progress()
    print('3/5 · 모델 호출 3라운드와 프로세스 메모리 측정',flush=True)
    t.bench(nets,info,train,folder)
    progress()
    print('4/5 · 39 점수 학습, 40 임계값 고정',flush=True)
    old=ref['rule']
    rule,gate=t.fit(old,t.queue(nets['torch'],batches[3],old),t.queue(nets['torch'],batches[4],old))
    locked=dict(code=source,weights=info['state_sha256'],selection=selection['selection_hash'],rule=rule)
    repeated=job.lock(root,'policy-43-v1',locked)
    job.save(folder,'frozen',dict(lock=locked,files=info['files']))
    result.update(gate=gate,cut=rule['cut'],repeat_policy=repeated,policy_digest=job.stable_digest(locked))
    progress()
    print('42 재실행 · 2,228칸 · 새 평가에 포함하지 않음',flush=True)
    result['replay42']=t.eval_group(nets,batches[5],rule)
    result['checks42']=compact_check(result['replay42'])
    progress()
    d.c.require(all(result['checks42'].values()),'기존 42단계 결과 불일치 · 새 평가 중단')
    print('43 · 신규 표본',len(batches[6]),'장',flush=True)
    result['fresh']=t.eval_group(nets,batches[6],rule)
    if result['fresh']:
        d.c.require(result['fresh']['n']==selection['groups']['43']['balance']['scored'],'43 채점 수 오류')
    result['memory_complete']=all(x['memory_mib']['measured'] for x in info['files'].values())
    result['pdf']=dict(completed=False,reason='pending')
    name='comparison-43-'+uid
    job.save(root,name,result)
    print('5/5 · 합성 PDF 4종 × 2회 × 3개 엔진',flush=True)
    result['pdf']=do_pdf(kit,nets,rule,folder)
    job.save(root,name,result)
    progress()
    for group in ('replay42','fresh'):
        if result[group]:
            for k,v in result[group]['engines'].items():
                print(group,k,'정답',v['raw']['correct'],'고정 검수',v['fixed'],flush=True)
    print('집계 저장',name+'.json · 개인 모델과 원본은 공유하지 마세요.')


if __name__=='__main__':
    try:
        root=Path.home()/'credit33-results'
        root.mkdir(exist_ok=True)
        run(Path(sys.argv[1]).resolve(),root,'--pdf-only' in sys.argv)
    except Exception as exc:
        if type(exc).__name__=='Stop':
            sys.exit('검사 중단 · '+str(exc))
        sys.exit('검사 중단 · '+str(error_info(exc)))
