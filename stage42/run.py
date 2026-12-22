"""Stage 42 offline job. Run via START-42.cmd with the existing stage 36 environment."""
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import json, sys, time, traceback, tempfile, os, subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'local41'))
import check as base
from check import c,s,r,b,ex,prev,quality,picker,eng,torch,cv2
import study as st


def save(folder, name, value):
    dst=folder/(name+'.json')
    tmp=folder/(name+'.part')
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False),encoding='utf-8')
    tmp.replace(dst)


def stable_digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,allow_nan=False).encode()).hexdigest()


def lock(folder, name, spec):
    data=json.dumps(spec,sort_keys=True,indent=2,allow_nan=False)
    path=folder/(name+'.json')
    if path.exists():
        c.require(path.read_text(encoding='utf-8')==data,'기존 42단계 고정 기록과 불일치 · 새 평가를 중단합니다.')
        return True
    with path.open('x',encoding='utf-8') as f:f.write(data)
    return False


def collect(ref,results,identity):
    print('ZIP 4개 선택 · 먼저 632 VS1.zip, VL1;.zip · 다음 71301 신청서 VS, VL',flush=True)
    pair=picker.choose('632')
    prior=picker.choose('71301')
    with ExitStack() as stack:
        images,rd=c.inventory(pair[0],'image',stack)
        labels,rl=c.inventory(pair[1],'label',stack)
        stats=[quality.audit() for _ in range(6)]
        seen=s.prior(prior)
        groups=[s.sample(images,labels,rl,stats[0])]
        groups.append(r.later(labels,rl,groups[0],stats[1]))
        groups.append(b.extra(labels,rl,*groups,stats[2]))
        for i in (3,4):groups.append(prev.tail(labels,rl,groups,stats[i]))
        original=dict(quality=dict(invalid_cells=dict(outside_or_empty_polygon=8,
                    dimension_mismatch=1140,multi_frame=4)),balance=dict(targets=2312),
                    counts=dict(selected_pages=250,selected_cells=1160))
        q,_,h=ex.prepare(groups[0],images,rd,stats[0],original)
        queues=[q]
        sources=[h]
        for i in range(1,5):
            q,h=r.fresh_queue(groups[i],images,rd,stats[i])
            queues.append(q)
            sources.append(h)
        base.check_identity(ref,seen,groups,sources)
        # The hash-ordered cursor excludes even previously passed-over nonnumeric pages.
        extra=prev.tail(labels,rl,groups,stats[5])
        if len(extra)==r.FRESH:
            extra+=prev.tail(labels,rl,[*groups,extra],stats[5])
        c.require(len({v[0] for v in extra})==len(extra),'신규 키 중복')
        q,h=r.fresh_queue(extra,images,rd,stats[5])
        spec=dict(input_hash=h,labels=r.signature(extra),candidates=len(extra),code=identity)
        repeated=lock(results,'selection-42-v1',spec)
        print('42 · 추가 후보',len(extra),'장 · 목록 고정 · 이전 실행 기록',repeated,flush=True)
        batches=[[] for _ in range(6)]
        for i,expected in enumerate(base.expected(ref)):
            def keep(key,part):
                if i or b.fold(key)==0:batches[i].append(part)
            base.collect(queues[i],rd,stats[i],seen,str(36+i),expected,keep)
        c.require(sum(map(len,batches[0]))==1421,'학습 분모 변경')
        counts=Counter()
        for _,part in b.crops(q,rd,stats[5],seen,counts,'42'):batches[5].append(part)
        n=sum(map(len,batches[5]))
        balance=b.balance(n,counts,stats[5])
        return batches,dict(balance=balance,candidates=len(extra),pages=len(batches[5]),
            repeat_selection=repeated,unscorable=dict(stats[5]['invalid_cells']),
            schema_unknown=stats[5]['scan']['unknown_schema'],selection_hash=stable_digest(spec))


def start_models(paths,ref):
    meta=ref['setup']['files']
    cnn=base.load_model(base.AmountNet,paths['cnn'],meta['cnn']['sha256'])
    vit=base.load_model(eng.StripViT,paths['vit'],meta['vit']['sha256'])
    fp=eng.Runner(eng.session(paths['fp32']))
    return cnn,vit,fp


def pdf_job(path,folder,out):
    # This child has no access to archive objects. Only four bundled synthetic PDFs are accepted.
    if os.environ.get('SKIP_PDF42')=='1':
        out['pdf']=dict(completed=False,reason='pdf_dependencies')
        return
    target=folder/'pdf.json'
    env=dict(os.environ,PYTHONPATH=str(ROOT)+os.pathsep+os.environ.get('PYTHONPATH',''))
    cmd=[sys.executable,'-B','-u',str(HERE/'pdf_job.py'),str(path),str(target)]
    try:
        result=subprocess.run(cmd,env=env,cwd=ROOT,timeout=480,check=False)
        if result.returncode==0 and target.exists():
            out['pdf']=json.loads(target.read_text(encoding='utf-8'))
        else:out['pdf']=dict(completed=False,reason='pdf_subprocess',code=result.returncode)
    except subprocess.TimeoutExpired:
        out['pdf']=dict(completed=False,reason='pdf_timeout')
    save(folder,'progress',out)


def run(root,folder,out):
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    ref=base.reference(root)
    paths=base.locate(root,ref)
    if len(paths)!=3:
        print('가중치 파일을 찾지 못했습니다. ZIP을 고르는 단계가 아닙니다.',flush=True)
        import tkinter as tk
        from tkinter.filedialog import askdirectory
        ui=tk.Tk()
        ui.withdraw()
        try:where=askdirectory(title='40단계 모델 폴더 · 파일 선택은 다음 단계',parent=ui)
        finally:ui.destroy()
        if where:paths.update(base.locate(Path(where),ref))
    rebuild=len(paths)<3
    if '--pdf-only' in sys.argv:
        c.require('fp32' in paths,'PDF 단독 검사에는 40단계 FP32 파일이 필요합니다.')
        pdf_job(paths['fp32'],folder,out)
        save(root,'pdf-only-42-'+folder.name.split('-')[-1],out)
        print('PDF 단독 실행 · 기대 결과 일치',out['pdf'].get('all_expected',False))
        return
    if rebuild:
        c.require(input('가중치가 없으면 원래 40단계 학습 칸으로 복원합니다. R 입력 후 Enter > ').strip().upper()=='R','사용자 취소')
    if not rebuild:
        cnn,vit,fp=start_models(paths,ref)
        pdf_job(paths['fp32'],folder,out)
    identity=stable_digest({p.name:base.sha(p) for p in
                            [*HERE.glob('*.py'),ROOT/'local41/check.py',ROOT/'serving/digits41.py',
                             ROOT/'records/42/protocol.md']})
    batches,selection=collect(ref,root,identity)
    out.update(selection=selection,recovered=rebuild,code=identity)
    if rebuild:
        training=[(eng.transform(a,'original'),y) for page in batches[0] for a,y in page]
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            dest=Path(tmp)/'restored'
            cnn,vit,fp,_=base.recover_models(training,ref,dest)
            pdf_job(dest/base.FILES['fp32'],folder,out)
    print('42 · 기존 40단계 원인 진단',flush=True)
    out['diagnostic']=st.diagnose(vit,fp,batches[4])
    for k in ('fp32','vit'):
        stats=out['diagnostic']['by_model'][k]['original']
        orig=ref['fresh']['metrics'][k]
        c.require(all(stats[v]==orig[v] for v in ('correct','wrong','hold')) and
                  stats['third']==orig['calls']['3'],k+' 40단계 재현 실패')
    save(folder,'progress',out)
    train=[row for pp in batches[1:3] for page in pp for row in page]
    students,trace=st.train_pair(cnn,vit,train)
    nets=[fp,*students]
    print('42 · 39단계 점수 학습 · 40단계 검수 한도 검사',flush=True)
    weights=st.fit_ranker(nets,batches[3])
    queue=st.get_queue(nets,weights,batches[4])
    cut=st.lock_cut(queue)
    rule=dict(weights=weights,cut=cut,networks=[eng.digest(net.net) for net in students],
              selection=selection['selection_hash'])
    out.update(training=dict(n=len(train),loss=trace),gate=st.policy(queue,cut),
               cut=cut,model_hash=stable_digest(rule))
    out['repeat_policy']=lock(root,'policy-42-v1',rule)
    save(folder,'progress',out)
    print('42 · 정책 고정 완료 · 기존 보정 자료의 기준 충족',out['gate']['limits_met'],flush=True)
    if batches[5]:
        print('42 · 고정 표본에서 실제 추론 중',flush=True)
        out['fresh']=st.evaluate(nets,vit,weights,ref['rule'],cut,batches[5])
        c.require(out['fresh']['n']==selection['balance']['scored'],'신규 채점 수 오류')
        print('신규 채점',out['fresh']['n'],'칸',out['fresh']['review'],flush=True)
    else:
        out['fresh']=None
        print('추가 표본 없음 · 이전 표본으로 대체하지 않음')
    out['pdf_pass']=out['pdf'].get('all_expected',False)
    if out['fresh']:
        rv=out['fresh']['review']
        out['checks']=dict(budget_wrong_change=rv['ranked']['budget']['wrong']-rv['fp32']['budget']['wrong'],
                           fixed_pass=rv['ranked']['fixed']['limits_met'],
                           budget_pass=rv['ranked']['budget']['limits_met'],
                           same_holds=rv['ranked']['budget']['hold']==rv['fp32']['budget']['hold'])
        print('검수 조건',out['checks'])
    print('PDF 8회 기대 결과 일치',out['pdf_pass'])
    out['complete']=bool(out['pdf'].get('completed') and out['fresh'])
    save(folder,'report',out)
    save(root,'comparison-42-'+folder.name.split('-')[-1],out)


if __name__=='__main__':
    try:
        root=Path.home()/'credit33-results'
        folder=root/('review-42-'+str(time.time_ns()))
        folder.mkdir(parents=True,exist_ok=False)
        out=dict(version='42.0',auto_registration=False,private_images_exported=False,complete=False)
        run(root,folder,out)
        prefix='pdf-only-42-' if '--pdf-only' in sys.argv else 'comparison-42-'
        print('집계 저장 · credit33-results/'+prefix+folder.name.split('-')[-1]+'.json')
    except c.Stop as exc:sys.exit('중단 · '+str(exc))
    except Exception as exc:
        f=traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit('중단 · '+type(exc).__name__+' · '+f.name+' '+str(f.lineno))
