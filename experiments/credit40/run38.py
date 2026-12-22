"""Stage 38. Local only, without row exports. Model selection and calibration never see evaluation labels."""
from pathlib import Path
from contextlib import ExitStack
from collections import Counter
import hashlib,json,time,sys,platform
import numpy as np
import run37 as r
from run37 import ex,s,c,picker,quality,Image
import policy38 as a
from eval38 import Study
from metrics37 import summary

HERE=Path(__file__).resolve().parent
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def previous(root,old,more,h1,h2,net):
    for f in sorted(root.glob('comparison-37-*.json'),reverse=True):
        try:
            z=json.loads(f.read_text(encoding='utf-8-sig'))
            p=z['plan']
            if p['version']!='37.0' or p['selection36']!=r.signature(old) or p['selection37']!=r.signature(more):continue
            if p['source36']!=h1 or p['source37']!=h2:continue
            if not all(p['code'][name]==sha(HERE/name) for name in ('run37.py','stage36.py','policy37.py','metrics37.py','quality632.py','schema632.py','exif36.py')):continue
            if p['freeze']!=sha(s.old.L/'freeze.json') or p['model']!=net['old'].info['sha256'] or p['trained_sha']!=net['print'].info['sha256']:continue
            if not z['replay']['replay_checked'] or p['fresh_candidates']!=len(more):continue
            return z
        except (ValueError,KeyError,TypeError,OSError):continue
    raise c.Stop('같은 36·37 표본과 일치하는 comparison-37 결과가 없습니다. 기존 결과와 동일 ZIP을 확인하세요.')

def extra(labels,rl,old,more,stats):
    if len(more)<r.FRESH:return []
    rows=r.later(labels,rl,more,stats)
    prev={v[0] for v in old+more}
    c.require(not any(v[0] in prev for v in rows),'표본 키 중복')
    return rows

def verify_base(agg,ref,balance):
    c.require(balance==ref['balance'] and agg['n']==ref['n'] and agg['pages']==ref['pages'],'37단계 채점 분모 불일치')
    if not agg['n']:return
    for name in ('vote','print_stop'):
        c.require(all(agg['metrics'][name][k]==ref['metrics'][name][k] for k in ('correct','wrong','hold','cer')),
                  '37단계 기존 판독 재현 실패')
    c.require(agg['transitions_from_print']['vote_to_print']==ref['transitions']['vote_to_print_stop'],'37단계 판정 이동 불일치')

def crops(queues,read,stats,seen,counts,stage):
    pages,areas=seen
    for name,jobs in queues.items():
        for i,(member,wh,rows,tag,h,flagged) in enumerate(jobs,1):
            if i==1 or i%25==0 or i==len(jobs):print(stage,name,i,'/',len(jobs),flush=True)
            data=read(member)
            c.require(hashlib.sha256(data).digest()==h,'고정 후 원본 변경')
            try:
                if name=='exif':im=ex.orient(data,wh,tag)
                else:im,_=quality.load_image(lambda _:data,None,wh)
            except (OSError,EOFError,ValueError,IndexError,TypeError,KeyError,SyntaxError,Image.DecompressionBombError,MemoryError,c.Stop):
                im=None
            if im is None:
                ex.mark(stats,'image_error',len(rows))
                continue
            with im:
                page=s.digest(im)
                if page in pages:
                    counts['duplicates']+=len(rows)
                    continue
                pages.add(page)
                group=[]
                for box,y in rows:
                    with im.crop(box) as cut:
                        key=s.digest(cut)
                        if key in areas:
                            counts['duplicates']+=1
                            continue
                        areas.add(key)
                        group.append((np.asarray(cut),y))
                if group:yield page,group

def balance(n,counts,stats):
    b=dict(targets=stats['selected']['numeric_cells'],scored=n,duplicates=counts['duplicates'],
           unscorable=sum(stats['invalid_cells'].values()))
    c.require(b['targets']==n+b['duplicates']+b['unscorable'],'채점 분모 불일치')
    return b

def fold(digest):
    val=int.from_bytes(hashlib.sha256(b'38-roles/v1'+digest).digest()[:4],'big')%10
    return 0 if val<6 else 1 if val<8 else 2

def development(net,queues,rd,stats,seen,ref):
    groups=[[],[],[]]
    count=Counter()
    pages=[0,0,0]
    for digest,part in crops(queues,rd,stats,seen,count,'36.5 보정'):
        role=fold(digest)
        pages[role]+=1
        for gray,y in part:
            groups[role].append((a.read_all(net,gray)[0],y))
    size=sum(map(len,groups))
    c.require(balance(size,count,stats)==ref['balance'] and sum(pages)==ref['pages'],'36.5 범위 변경')
    c.require(all(groups),'보정에 필요한 페이지 부족')
    model,cal=a.learn(groups)
    cal['fold_pages']=pages
    return model,cal

def evaluate(net,q,rd,stats,seen,model,meta,fresh,ref=None):
    counts=Counter()
    study=Study(model,meta)
    for _,part in crops(q,rd,stats,seen,counts,'38 신규' if fresh else '37 재현'):
        for gray,y in part:study.add(gray,y,net,independent=fresh)
        study.endpage(len(part))
    z=study.report()
    b=balance(z['n'],counts,stats)
    if ref is not None:verify_base(z,ref,b)
    z.update(balance=b,quality=stats,previous_checked=ref is not None)
    if z['n']:
        gain=z['metrics']['fusion']['correct']-z['metrics']['print_stop']['correct']
        dw=z['metrics']['fusion']['wrong']-z['metrics']['print_stop']['wrong']
        z['worst_case_improvement']=gain>b['unscorable'] and dw+b['unscorable']<=0
    return z

def show(label,z):
    print('38단계',label,z['pages'],'장',z['n'],'칸',z['balance'])
    if not z['n']:
        print('채점 가능한 추가 자료 없음 · 성능 미검증')
        return
    print('print_stop 오답 진단',z['metrics']['print_stop']['wrong'],'칸')
    for k,v in z['print_errors'].items():print(k,dict(v))
    for name,v in z['metrics'].items():
        times=z['times'].get(name)
        ms=' · 별도 시간 미측정' if times is None else ' · p50/p95 ms %.3f / %.3f'%(times['p50_ms'],times['p95_ms'])
        print(name,'정답',v['correct'],'오기입',v['wrong'],'보류',v['hold'],'CER',format(v['cer'],'.2%'),ms)
    print('기존 후보 분할',dict(z['baseline_partition']))
    for name in ('pair','fusion'):
        print(name,'기존 단독 정답 회수 등',dict(z['by_partition'][name]))
        print('print_stop →',name,z['transitions_from_print'][name],z['paired_page_ci95_pp'][name])
    print('정답률 차이 %p',round(z['delta_pp'],3),'채점분 개선',z['accuracy_improved'],'판정 불가 최악 조건 개선',z['worst_case_improvement'])
    print('Brier 전후',round(z['risk_before']['brier'],5),round(z['risk_after']['brier'],5))
    print('ECE 전후',round(z['risk_before']['ece'],5),round(z['risk_after']['ece'],5),'추가 vote 호출',z['old_needed'],'칸')
    print('print_stop 검수 27.5%',z['print_review'])
    for k in ('10pct','27.5pct','strict'):print('fusion 검수',k,z['review'][k])
    print('이론상 최소 보류',z['review']['oracle_min_hold'],'· 자동 등록 없음',flush=True)

def locked(root,plan):
    key='lock38-'+plan['selection37']
    f=root/(key+'.json')
    if f.exists():
        prev=json.loads(f.read_text())
        c.require(prev==plan,'고정된 실행 조건과 다릅니다. 같은 표본의 사후 조정을 막기 위해 중단합니다.')
        print('고정 표본 재실행 · 새 표본으로 간주하지 않음')
    else:s.save(root,key,plan)

def run(pair,prior,root):
    start=time.perf_counter()
    with ExitStack() as stack:
        images,rd=c.inventory(pair[0],'image',stack)
        labels,rl=c.inventory(pair[1],'label',stack)
        A,B,C=[quality.audit() for _ in range(3)]
        old=s.sample(images,labels,rl,A)
        ref,_=r.previous(root,old)
        net=a.networks()
        if prior is None:
            print('71301 신청서 VS → VL을 선택하세요.',flush=True)
            prior=picker.choose('71301')
        seen=s.prior(prior)
        q0,_,h0=ex.prepare(old,images,rd,A,ref)
        more=r.later(labels,rl,old,B)
        q1,h1=r.fresh_queue(more,images,rd,B)
        base=previous(root,old,more,h0,h1,net)
        nxt=extra(labels,rl,old,more,C)
        q2,h2=r.fresh_queue(nxt,images,rd,C)
        prior_hashes=[hashlib.sha256(b''.join(sorted(group))).hexdigest() for group in seen]
        plan=dict(version='38.0',prior_hashes=prior_hashes,source36=h0,source37=h1,source38=h2,selection36=r.signature(old),
                  selection37=r.signature(more),selection38=r.signature(nxt),new_candidates=len(nxt),
                  criteria='fusion vs print_stop: more correct, no increase in wrong; risk <=1%, holds <=27.5%',
                  methods=list(a.MODES),split='page hash 6:2:2 / prior 37 diagnostic / next 256',
                  models={k:v.info['sha256'] for k,v in net.items()},
                  hashes={f.name:sha(f) for f in sorted(HERE.glob('*.py'))},
                  limits='exact key and pixel exclusion; no writer, transaction or template identity available')
        locked(root,plan)
        print('후속 평가 계획 고정 · 추가 후보',len(nxt),'장 · 36.5만 후보 선택·보정에 사용',flush=True)
        model,meta=development(net,q0,rd,A,seen,base['replay'])
        print('선택·보정·한도 검증',meta,flush=True)
        ident=str(time.time_ns())
        runtime=dict(python=platform.python_version(),numpy=np.__version__,torch=str(r.torch.__version__),
                     pillow=r.PIL.__version__,opencv=r.cv2.__version__)
        run_info=dict(plan=plan,calibration=meta,runtime=runtime,registration=False)
        s.save(root,'setup-38-'+ident,run_info)
        prior_result=evaluate(net,q1,rd,B,seen,model,meta,False,base['fresh'])
        show('37 추가분 일치',prior_result)
        s.save(root,'diagnosis-38-'+ident,dict(**run_info,diagnosis=prior_result))
        test=evaluate(net,q2,rd,C,seen,model,meta,True)
        show('신규 표본',test)
        print('신규 구조 확인 필요',C['scan']['unknown_schema'],'장 · 판정 불가',dict(C['invalid_cells']))
        out=dict(**run_info,diagnosis=prior_result,fresh=test,wall_s_including_picker=time.perf_counter()-start)
        path=s.save(root,'comparison-38-'+ident,out)
        print('38단계 완료 · 로컬 집계 ~/credit33-results/'+path.name)
        return out

if __name__=='__main__':
    try:
        for stream in (sys.stdout,sys.stderr):
            if hasattr(stream,'reconfigure'):stream.reconfigure(errors='replace')
        root=Path.home()/'credit33-results'
        for pattern in ['external-36-*.json','external-365-*.json','comparison-37-*.json']:
            c.require(any(root.glob(pattern)),'credit33-results에 필요한 집계가 없습니다 · '+pattern)
        run(picker.choose('632'),None,root)
    except c.Stop as exc:sys.exit('검사 중단 · '+str(exc))
    except Exception as exc:
        import traceback
        frame=traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit('중단 · '+type(exc).__name__+' · '+frame.name+' '+str(frame.lineno)+' · 원본과 경로 공유 금지')
