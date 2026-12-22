"""Offline CPU replay, matched training, quantization, calibration and held-out verification."""
from pathlib import Path
import hashlib,time,sys,traceback,json,platform
from collections import Counter
from contextlib import ExitStack
import run39 as prev
from run39 import r,s,c,b,quality,ex,picker,sha
import engine40 as eng
import risk40
from score40 import score,show
D=Path(__file__).resolve().parent

def find39(root,ref38,new,h):
    for path in sorted(root.glob('comparison-39-*.json'),reverse=True):
        try:
            y=json.loads(path.read_text(encoding='utf-8-sig'))
            p=y['plan']
            if (p['version']=='39.0' and p['previous']==ref38['plan'] and p['selection39']==r.signature(new)
                and p['source39']==h and p['new_candidates']==len(new)
                and all(p['code'][k]==sha(D/k) for k in ('train39.py','run39.py','metrics39.py','policy39.py'))):
                return y
        except (ValueError,TypeError,KeyError,OSError):continue
    raise c.Stop('같은 입력과 코드의 comparison-39 집계 필요')

def freeze(root,plan):
    name=('lock40-user-' if plan['exercise'] else 'lock40-')+plan['selection39']
    for other in root.glob('lock40-*'+plan['selection39']+'.json'):
        existing=json.loads(other.read_text())
        if existing.get('exercise')!=plan['exercise'] and other.name!=name+'.json':
            c.require(dict(existing,exercise=plan['exercise'])==plan,'실습과 기준 표본이 다릅니다.')
            print('이전과 같은 표본으로 실행 · 신규 독립 평가 아님')
    fn=root/(name+'.json')
    if fn.exists():
        c.require(json.loads(fn.read_text())==plan,'고정 조건 변경 · 기존 기록과 입력 확인')
        print('같은 표본 재실행 · 독립 검증 수를 늘리지 않음')
    else:s.save(root,name,plan)

def collect(q,rd,stats,seen,idx,ref,keep):
    counts=Counter()
    pages=cells=0
    for key,part in b.crops(q,rd,stats,seen,counts,idx):
        if keep:keep(key,part)
        pages+=1
        cells+=len(part)
    c.require(b.balance(cells,counts,stats)==ref['balance'] and pages==ref['pages'],idx+' 분모 불일치')

def calculate(nets,rule,q,rd,stats,seen,title):
    count=Counter()
    stream=(part for _,part in b.crops(q,rd,stats,seen,count,title))
    report=score(nets,rule,stream)
    report.update(balance=b.balance(report['n'],count,stats),quality=stats)
    show(title,report)
    return report

def match(replay,expected):
    c.require(replay['pages']==expected['pages'] and replay['balance']==expected['balance'],'39 비교 분모 불일치')
    if not replay['n']:return None
    a=replay['metrics']['cnn']
    v=expected['metrics']['tuned']
    return all(a[k]==v[k] for k in ('correct','wrong','hold','cer'))

def run(pair,prior,root):
    step=None
    exercise=False
    if '--hands-on' in sys.argv:
        from practice.my_vit import step
        exercise=sha(D/'practice'/'my_vit.py')
    t=time.perf_counter()
    with ExitStack() as stack:
        images,rd=c.inventory(pair[0],'image',stack)
        labels,rl=c.inventory(pair[1],'label',stack)
        stats=[quality.audit() for _ in range(5)]
        original=s.sample(images,labels,rl,stats[0])
        ref36,_=r.previous(root,original)
        old=prev.ranks.networks()
        if prior is None:prior=picker.choose('71301')
        seen=s.prior(prior)
        q0,_,h0=ex.prepare(original,images,rd,stats[0],ref36)
        group1=r.later(labels,rl,original,stats[1])
        q1,h1=r.fresh_queue(group1,images,rd,stats[1])
        ref37=b.previous(root,original,group1,h0,h1,old)
        group2=b.extra(labels,rl,original,group1,stats[2])
        q2,h2=r.fresh_queue(group2,images,rd,stats[2])
        ref38=prev.reference(root,original,group1,group2,(h0,h1,h2),seen,old)
        group3=prev.tail(labels,rl,[original,group1,group2],stats[3])
        q3,h3=r.fresh_queue(group3,images,rd,stats[3])
        ref39=find39(root,ref38,group3,h3)
        fresh=prev.tail(labels,rl,[original,group1,group2,group3],stats[4])
        q4,h4=r.fresh_queue(fresh,images,rd,stats[4])
        plan=dict(version='40.0',exercise=exercise,selection39=r.signature(group3),selection40=r.signature(fresh),
                  candidates=len(fresh),previous=ref39['plan'],source40=h4,
                  code={p.name:sha(p) for p in sorted(D.glob('*.py'))},
                  init=sha(D/'strip.pt'),prior=ref39['setup']['train']['trained'],
                  compare='same 36.5 fold0, 4 epochs. primary: fresh field exact and wrong counts vs CNN',
                  rule='no rise in gate Brier or ECE, then min Brier. risk<=1%, hold<=27.5%',
                  registration=False)
        freeze(root,plan)
        print('40단계 신규 후보 고정',len(fresh),'장 · 39 재현 표본과 별도',flush=True)
        groups=[[],[],[]]
        npages=[0,0,0]
        def add(key,part):
            role=b.fold(key)
            npages[role]+=1
            if role==0:groups[0].extend((eng.transform(x,'original'),y) for x,y in part)
            else:groups[role].extend(part)
        collect(q0,rd,stats[0],seen,'36.5 개발',ref37['replay'],add)
        c.require(list(map(len,groups))==ref39['setup']['cells'] and npages==ref39['setup']['pages'],'학습 분할 변경')
        collect(q1,rd,stats[1],seen,'37 중복 검사',ref37['fresh'],None)
        collect(q2,rd,stats[2],seen,'38 중복 검사',ref38['fresh'],None)
        ident=str(time.time_ns())
        folder=root/('private-40-'+ident)
        nets,meta=eng.prepare(old['print'],groups[0],folder,plan['prior'],step=step)
        rule=risk40.build(nets['cnn'],groups[1],groups[2])
        print('CNN 신뢰도 선택',rule['chosen'],'엄격 기준 가능',rule['feasible'],flush=True)
        for k,v in meta['files'].items():
            print(k,v['bytes'],'bytes · 모델 1회 p50/p95 ms',round(v['model_p50'],4),round(v['model_p95'],4))
        runtime=dict(python=platform.python_version(),torch=str(eng.torch.__version__),numpy=eng.np.__version__,
                     onnx=eng.onnx.__version__,ort=eng.ort.__version__,pillow=r.PIL.__version__,threads=1)
        result=dict(plan=plan,runtime=runtime,setup=meta,rule=rule,registration=False)
        s.save(root,'setup-40-'+ident,result)
        replay=calculate(nets,rule,q3,rd,stats[3],seen,'39 재현')
        same=match(replay,ref39['fresh'])
        print('39단계 가중치 일치',meta['checks']['hash_match'],'· 집계 일치',same,flush=True)
        result.update(replay=replay,score_match=same)
        s.save(root,'replay-40-'+ident,result)
        if same is False:
            raise c.Stop('39단계 집계 불일치 · 재현 기록 저장 · 미사용 표본 판독 전 중단')
        test=calculate(nets,rule,q4,rd,stats[4],seen,'40 신규')
        result.update(fresh=test,wall_s_including_picker=time.perf_counter()-t)
        path=s.save(root,'comparison-40-'+ident,result)
        print('신규 판정 불가',dict(stats[4]['invalid_cells']),'구조 미확인',stats[4]['scan']['unknown_schema'],'장')
        print('로컬 모델 ~/credit33-results/'+folder.name+' · 외부 공유 금지')
        print('40단계 완료 ~/credit33-results/'+path.name,flush=True)
        return result

if __name__=='__main__':
    try:
        if '--hands-on' in sys.argv:
            from practice.check import verify
            try:verify()
            except NotImplementedError as exc:sys.exit('실습 미완성 · practice/my_vit.py · '+str(exc))
            except Exception as exc:sys.exit('실습 검사 실패 · '+type(exc).__name__+' · '+str(exc)[:300])
            if '--check-only' in sys.argv:sys.exit(0)
        root=Path.home()/'credit33-results'
        for stream in (sys.stdout,sys.stderr):
            if hasattr(stream,'reconfigure'):stream.reconfigure(errors='replace')
        for pattern in ['external-36-*.json','external-365-*.json','comparison-37-*.json','comparison-38-*.json','comparison-39-*.json']:
            c.require(any(root.glob(pattern)),'credit33-results 필수 집계 누락 · '+pattern)
        print('40단계 연구용 CPU 학습 · 모델 로컬 저장 · 네트워크 전송과 전산 등록 없음')
        run(picker.choose('632'),None,root)
    except c.Stop as exc:sys.exit('검사 중단 · '+str(exc))
    except Exception as exc:
        frame=traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit('중단 · '+type(exc).__name__+' · '+frame.name+' '+str(frame.lineno)+' · 개인 경로 공유 금지')
