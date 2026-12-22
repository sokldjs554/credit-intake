"""Stage 39. Approved local research only. No network and no raw outputs."""
from pathlib import Path
from contextlib import ExitStack
from collections import Counter
import hashlib,json,sys,platform,time,traceback
import numpy as np
import run38 as b
from run38 import r,s,c,quality,ex,picker,sha
import train39 as tr
import policy37 as ocr
import policy38 as ranks
import policy39 as p
from metrics39 import Study,show

HERE=Path(__file__).resolve().parent

def reference(root,old,more,prior,h,seen,nets):
    fingerprints=[hashlib.sha256(b''.join(sorted(g))).hexdigest() for g in seen]
    keys=dict(version='38.0',prior_hashes=fingerprints,source36=h[0],source37=h[1],source38=h[2],
              selection36=r.signature(old),selection37=r.signature(more),selection38=r.signature(prior),
              new_candidates=len(prior),models={k:v.info['sha256'] for k,v in nets.items()})
    for path in sorted(root.glob('comparison-38-*.json'),reverse=True):
        try:
            z=json.loads(path.read_text(encoding='utf-8-sig'))
            plan=z['plan']
            if not all(plan[k]==v for k,v in keys.items()):continue
            if not all(plan['hashes'][k]==sha(HERE/k) for k in
                      ('run38.py','eval38.py','policy38.py','policy37.py','stage36.py','specialist.py')):continue
            if not z['diagnosis']['previous_checked'] or not z['fresh']['n']:continue
            return z
        except (KeyError,TypeError,OSError,ValueError):continue
    raise c.Stop('같은 자료·모델로 실행한 comparison-38 집계가 필요합니다.')

def lock(root,plan):
    name='lock39-'+plan['selection38']
    file=root/(name+'.json')
    if file.exists():
        c.require(json.loads(file.read_text())==plan,'이전 39단계 고정 조건 변경 · 기존 잠금을 유지하세요.')
        print('같은 고정 표본 재실행 · 독립 표본 추가 아님')
    else:s.save(root,name,plan)

def pages(queue,rd,stats,seen,counts,stage):
    yield from b.crops(queue,rd,stats,seen,counts,stage)

def fit(nets,queues,rd,stats,seen,ref37,ref38):
    folds=[[],[],[]]
    sizes=[0,0,0]
    counter=Counter()
    examples=[]
    for key,rows in pages(queues[0],rd,stats[0],seen,counter,'36.5 개발'):
        role=b.fold(key)
        sizes[role]+=1
        for x,y in rows:
            if role==0:
                raw={k:ocr.exact(nets[k],x,True) for k in ('print','old')}
                for v,f in ranks.features(raw).items():examples.append((f,v==y))
                folds[0].append((tr.transform(x,'original'),y))
            else:folds[role].append((x,y))
    cells=list(map(len,folds))
    reference=ref38['calibration']
    c.require(cells==reference['fold_cells'] and sizes==reference['fold_pages'] and
              b.balance(sum(cells),counter,stats[0])==ref37['replay']['balance'],'36.5 분할 또는 분모 변경')
    c.require(bool(examples) and all(cells),'학습·보정 표본 부족')
    model={'pair':ranks.fit(examples,28)}
    nets['tuned'],train=tr.train(nets['print'],folds[0])
    folds[0].clear()
    resolver=[]
    counts=Counter()
    n=pg=routes=0
    for _,part in pages(queues[1],rd,stats[1],seen,counts,'37 선택기'):
        pg+=1
        for x,y in part:
            n+=1
            base,raw=p.base_read(nets,x,model['pair'])
            if not p.route(base):continue
            routes+=1
            t=ocr.exact(nets['tuned'],x,True)
            resolver.extend((f,v==y) for v,f in p.inputs(base,raw,t))
    c.require(pg==ref37['fresh']['pages'] and b.balance(n,counts,stats[1])==ref37['fresh']['balance'],
              '37단계 표본 범위 변경')
    model['resolver']=ranks.fit(resolver,14)
    if not resolver:
        print('37단계 재판독 선택 학습 표본 없음 · 선택형은 기존 pair 유지')
    cal=p.collect(nets,model,folds[1])
    gate=p.collect(nets,model,folds[2])
    rules={k:p.calibrate(cal[k],gate[k]) for k in cal}
    meta=dict(pages=sizes,cells=cells,train=train,calibration=rules,selector_n=n,routes=routes,
              selector_candidates=len(resolver),selector_hashes={k:hashlib.sha256(w.tobytes()).hexdigest()
                                                               for k,w in model.items()})
    return model,rules,meta

def verify(z,ref):
    c.require(z['n']==ref['n'] and z['pages']==ref['pages'] and z['balance']==ref['balance'],'38 재현 분모 불일치')
    for k in ('correct','wrong','hold','cer'):
        c.require(z['metrics']['pair'][k]==ref['metrics']['pair'][k],'38 pair 재현 불일치 · 이전 환경을 확인하세요.')

def evaluate(net,q,rd,stats,seen,model,rules,ref=None):
    count=Counter()
    study=Study(net,model,rules)
    for _,part in pages(q,rd,stats,seen,count,'38 재현' if ref is not None else '39 신규'):
        study.page(part)
    z=study.report()
    z.update(balance=b.balance(z['n'],count,stats),quality=stats)
    if ref is not None:verify(z,ref)
    if z['n']:
        new,base=[z['metrics'][k] for k in ('selective','pair')]
        missing=z['balance']['unscorable']
        z['worst_case']=(new['correct']>base['correct']+missing and new['wrong']+missing<=base['wrong'])
    return z

def tail(labels,rl,groups,stats):
    if len(groups[-1])<r.FRESH:return []
    extra=r.later(labels,rl,groups[-1],stats)
    forbidden={row[0] for g in groups for row in g}
    c.require(not any(row[0] in forbidden for row in extra),'신규 표본 중복')
    return extra

def run(pair,prior,root):
    t0=time.perf_counter()
    with ExitStack() as stack:
        images,rd=c.inventory(pair[0],'image',stack)
        labels,rl=c.inventory(pair[1],'label',stack)
        stats=[quality.audit() for _ in range(4)]
        original=s.sample(images,labels,rl,stats[0])
        ref36,_=r.previous(root,original)
        nets=ranks.networks()
        if prior is None:prior=picker.choose('71301')
        seen=s.prior(prior)
        q0,_,h0=ex.prepare(original,images,rd,stats[0],ref36)
        more=r.later(labels,rl,original,stats[1])
        q1,h1=r.fresh_queue(more,images,rd,stats[1])
        ref37=b.previous(root,original,more,h0,h1,nets)
        past=b.extra(labels,rl,original,more,stats[2])
        q2,h2=r.fresh_queue(past,images,rd,stats[2])
        ref38=reference(root,original,more,past,(h0,h1,h2),seen,nets)
        new=tail(labels,rl,[original,more,past],stats[3])
        q3,h3=r.fresh_queue(new,images,rd,stats[3])
        plan=dict(version='39.0',selection38=r.signature(past),selection39=r.signature(new),
                  source39=h3,new_candidates=len(new),previous=ref38['plan'],
                  code={f.name:sha(f) for f in sorted(HERE.glob('*.py'))},
                  seed=tr.SEED,route_below=p.LIMIT,epochs=tr.EPOCHS,
                  primary='selective vs pair: more correct and no additional wrong',
                  roles='36.5 fold0 OCR and pair, fold1 calibration, fold2 gate, 37 resolver, 38 replay, 39 next 256',
                  limits=dict(accepted_error_bps=100,hold_per_200=55),registration=False)
        lock(root,plan)
        print('표본·기준 고정 · 신규 후보',len(new),'장 · 38단계까지 평가한 문서는 신규 제외',flush=True)
        model,rules,meta=fit(nets,[q0,q1],rd,stats,seen,ref37,ref38)
        stamp=str(time.time_ns())
        runtime=dict(python=platform.python_version(),torch=str(r.torch.__version__),pillow=r.PIL.__version__,
                     numpy=np.__version__,opencv=r.cv2.__version__,threads=r.torch.get_num_threads())
        payload=dict(plan=plan,setup=meta,runtime=runtime,registration=False)
        s.save(root,'setup-39-'+stamp,payload)
        print('학습 칸·보정 칸·한도 결정 칸',meta['cells'],'37 재판독 학습 칸',meta['routes'])
        print('보정 기준',rules,flush=True)
        replay=evaluate(nets,q2,rd,stats[2],seen,model,rules,ref38['fresh'])
        show('39단계 38 pair 재현 일치',replay)
        payload.update(replay=replay)
        s.save(root,'replay-39-'+stamp,payload)
        test=evaluate(nets,q3,rd,stats[3],seen,model,rules)
        show('39단계 신규 표본',test)
        print('신규 구조 확인 필요',stats[3]['scan']['unknown_schema'],'장 · 판정 불가',dict(stats[3]['invalid_cells']))
        payload.update(fresh=test,wall_s_including_picker=time.perf_counter()-t0)
        path=s.save(root,'comparison-39-'+stamp,payload)
        print('39단계 완료 · 로컬 집계 ~/credit33-results/'+path.name,flush=True)
        return payload

if __name__=='__main__':
    try:
        for stream in (sys.stdout,sys.stderr):
            if hasattr(stream,'reconfigure'):stream.reconfigure(errors='replace')
        root=Path.home()/'credit33-results'
        for pattern in ['external-36-*.json','external-365-*.json','comparison-37-*.json','comparison-38-*.json']:
            c.require(any(root.glob(pattern)),'credit33-results에서 집계를 찾지 못했습니다 · '+pattern)
        print('39단계 · 632 기존 개발 페이지로 로컬 추가 학습 · 외부 전송 및 자동 등록 없음')
        run(picker.choose('632'),None,root)
    except c.Stop as exc:sys.exit('검사 중단 · '+str(exc))
    except Exception as exc:
        frame=traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit('중단 · '+type(exc).__name__+' · '+frame.name+' '+str(frame.lineno)+' · 원본과 경로 공유 금지')
