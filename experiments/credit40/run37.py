"""Read approved local ZIPs only. No row-level output or automatic registration."""
from pathlib import Path
from contextlib import ExitStack
from collections import Counter
from time import time_ns,perf_counter
import hashlib,sys,json,zipfile,platform,warnings
import numpy as np
import torch,cv2,PIL
import exif36 as ex
from exif36 import audit,s,c,quality,picker,Image
import policy37 as pol
from metrics37 import Bench,calibrate
from credit29.reader import frozen
import my_policy32
import specialist

FRESH=256
def signature(seq):
    h=hashlib.sha256()
    for k,d,*_ in seq:
        h.update(hashlib.sha256(k.encode()).digest()+d)
    return h.hexdigest()

def previous(root,chosen):
    r=audit.prior_report(root,chosen)
    for path in sorted(root.glob('external-365-*.json'),reverse=True):
        try:
            data=json.loads(path.read_text(encoding='utf-8-sig'))
            plan=data['plan']
            if (plan['version']=='36.5' and plan['original_plan']==r['plan'] and
                plan['exif_sha']==s.old.sha(Path(ex.__file__)) and
                plan['audit_sha']==s.old.sha(Path(audit.__file__)) and
                ex.replay_matches(data['groups']['original'],r)):
                return r,data
        except (ValueError,OSError,TypeError,KeyError):
            continue
    raise c.Stop('같은 표본의 external-365 결과와 36.4 원본 기록을 확인하세요.')

def calibration(pair,net):
    # Same 200 candidate crops as stage 35. Only this source supplies threshold labels.
    with ExitStack() as stack:
        images,rd=c.inventory(pair[0],'image',stack)
        labels,rl=c.inventory(pair[1],'label',stack)
        rows=[]
        for k in sorted(images,key=lambda k:hashlib.sha256(('credit35-v1/'+k).encode()).digest()):
            raw=rd(images[k])
            wh=c.size(raw)
            obj=json.loads(rl(labels[k]).decode('utf-8-sig'))
            page,err=quality.load_image(lambda _:raw,None,wh)
            c.require(page is not None,'보정 페이지 오류')
            with page:
                for box,txt,_ in c.regions(obj,'71301',k,wh,{}):
                    y=c.number(txt)
                    if not 2<=len(y)<=8:continue
                    with page.crop(box) as crop:
                        pred=pol.exact(net,np.asarray(crop),True)
                    safety=pol.priority(pred)
                    rows.append(dict(same=safety>0,score=max(safety,0.),exact=y==pred.text))
                    if len(rows)==200:return calibrate(rows)
    raise c.Stop('71301 보정 표본 부족')

def later(labels,rl,old,stats):
    # Everything through the previous selection boundary, even non-numeric pages, is off limits.
    order=lambda k:hashlib.sha256(s.SEED+k.encode()).digest()
    boundary=order(old[-1][0])
    chosen=[]
    for k in sorted(labels,key=order):
        if order(k)<=boundary:continue
        try:
            data=rl(labels[k])
            info=quality.candidate(data,stats)
        except (c.Stop,UnicodeError,ValueError,TypeError,KeyError,IndexError,OverflowError,zipfile.BadZipFile):
            stats['scan']['unknown_schema']+=1
            continue
        if info:
            chosen.append((k,hashlib.sha256(data).digest(),*info))
            if len(chosen)==FRESH:break
    return chosen

def fresh_queue(items,images,read,stats):
    queues=dict(original=[],exif=[])
    digest=hashlib.sha256()
    for i,(k,_,wh,rows,n) in enumerate(items,1):
        if i==1 or i%50==0:print('추가 표본 검사',i,'/',len(items),flush=True)
        if not rows:
            stats['failed_pages']['no_usable_region']+=1
            continue
        try:
            data=read(images[k])
            h=hashlib.sha256(data).digest()
            digest.update(h)
            group,tag,_=ex.classify(data,wh)
        except (OSError,EOFError,ValueError,IndexError,TypeError,KeyError,SyntaxError,
                zipfile.BadZipFile,c.Stop,Image.DecompressionBombError,MemoryError):
            ex.mark(stats,'image_error',len(rows))
            continue
        if group not in queues:
            ex.mark(stats,group,len(rows))
        else:
            queues[group].append((images[k],wh,rows,tag,h,group=='original' and tag in range(2,9)))
    return queues,digest.hexdigest()

def score(queues,read,stats,seen,net,trained,threshold,ref=None):
    pages,crops=seen
    bench=Bench(net,threshold,trained)
    replay=ex.Summary()
    counts=Counter()
    for group in ('original','exif'):
        for i,(member,wh,rows,tag,h,flagged) in enumerate(queues[group],1):
            if i==1 or i%20==0 or i==len(queues[group]):
                print(group,i,'/',len(queues[group]),'· 누적',len(bench.scores),'칸',flush=True)
            data=read(member)
            c.require(hashlib.sha256(data).digest()==h,'고정 이후 이미지 변경')
            try:
                if group=='exif':page=ex.orient(data,wh,tag)
                else:page,_=quality.load_image(lambda _:data,None,wh)
            except (OSError,EOFError,ValueError,IndexError,TypeError,KeyError,SyntaxError,
                    Image.DecompressionBombError,MemoryError,c.Stop):page=None
            if page is None:
                ex.mark(stats,'exif_decode_failure' if group=='exif' else 'image_error',len(rows))
                continue
            with page:
                d=s.digest(page)
                if d in pages:
                    counts['duplicate_pages']+=1
                    counts['duplicates']+=len(rows)
                    continue
                pages.add(d)
                records=[]
                for box,y in rows:
                    with page.crop(box) as crop:
                        d=s.digest(crop)
                        if d in crops:
                            counts['duplicates']+=1
                            continue
                        crops.add(d)
                        records.append((y,bench.add(np.asarray(crop),y)))
                replay.page(records)
                bench.endpage(len(records))
    b=dict(targets=stats['selected']['numeric_cells'],scored=len(bench.scores),
           duplicates=counts['duplicates'],unscorable=sum(stats['invalid_cells'].values()))
    c.require(b['targets']==b['scored']+b['duplicates']+b['unscorable'],'숫자 칸 검산 실패')
    if ref is not None:
        c.require(ex.replay_matches(replay.report(),ref) and b==ref['balance'],'36.5 성능 재현 실패 · 후속 평가 중단')
    result=bench.report() if bench.scores else dict(n=0,pages=0)
    result.update(quality=stats,balance=b,replay_checked=ref is not None,registration=False)
    return result

def show(label,r):
    print('37단계',label,r['pages'],'장',r['n'],'칸',r['balance'])
    if not r['n']:
        print('평가 가능 칸 없음 · 성능 미확인')
        return
    for name,x in r['metrics'].items():
        print(name,'정답',x['correct'],'오기입',x['wrong'],'보류',x['hold'],
              'CER',format(x['cer'],'.2%'),'p50/p95 ms',round(x['p50_ms'],3),round(x['p95_ms'],3),
              '합계 초',round(x['total_ms']/1000,2),'재판독',format(x['reread'],'.1%'),
              '3회 이상',format(x['third_or_more'],'.1%'))
    print('vote → adaptive',r['transitions']['vote_to_adaptive'],'페이지 차이 95% 구간 %p',r['paired_adaptive_minus_vote_pp'])
    print('vote → print_stop',r['transitions']['vote_to_print_stop'],'차이 95% 구간 %p',r['paired_print_minus_vote_pp'])
    print('인쇄체 동시 개선',r['print_stop_improves'],'· 검수 기준 print_stop')
    print('공통 오답',r['both_wrong'])
    for k,v in r['breakdown'].items():print(k,dict(v))
    print('조기 종료 동일',r['stop_matches_all'],'속도 개선',r['stop_faster'],'선택형 동시 개선',r['adaptive_improves'])
    print('10% 검수',r['review']['10pct'])
    print('27.5% 검수',r['review']['27.5pct'])
    print('고정 기준',r['review']['strict'],'이론상 최소 보류',r['review']['oracle_min_hold'])
    print('판정 불가',dict(r['quality']['invalid_cells']),'구조 확인 필요',r['quality']['scan']['unknown_schema'],'장')
    print('자동 등록 없음',flush=True)

def run(pair,prior,root):
    start=perf_counter()
    with ExitStack() as stack:
        images,read=c.inventory(pair[0],'image',stack)
        labels,rl=c.inventory(pair[1],'label',stack)
        stats=quality.audit()
        chosen=s.sample(images,labels,rl,stats)
        ref,base=previous(root,chosen)
        pin=s.old.sha(s.old.L/'freeze.json')
        c.require(pin==ref['plan']['stage33_freeze'] and s.old.sha(Path(s.old.__file__))==s.PIN and
                  json.loads((s.old.L/'paired.json').read_text())['freeze']==pin,'기존 모델 기록 확인 필요')
        config,nets=frozen(s.old.M,s.old.L,['noise'])
        net=nets['noise']
        c.require(net.info['sha256']==s.NOISE,'모델 체크섬 불일치')
        if prior is None:
            print('이어서 71301 신청서 VS → VL 선택',flush=True)
            prior=picker.choose('71301')
        seen=s.prior(prior)
        print('71301 보정 시작 · 200칸',flush=True)
        trained=specialist.load(net)
        cal=calibration(prior,trained)
        print('보정 한도 충족',cal['feasible'],'· 불충족이면 엄격 정책은 전량 보류',flush=True)
        queues,_,source=ex.prepare(chosen,images,read,stats,ref)
        c.require(source==base['plan']['source_digest'],'36.5 원본 해시 불일치')
        more=quality.audit()
        new=later(labels,rl,chosen,more)
        q2,src2=fresh_queue(new,images,read,more)
        ident=str(time_ns())
        plan=dict(version='37.0',calibration=cal,model=s.NOISE,trained_sha=trained.info['sha256'],freeze=pin,
                  source36=source,selection36=signature(chosen),selection37=signature(new),
                  source37=src2,fresh_candidates=len(new),fresh_scan=more['scan'],
                  heldout_rule='next 256 eligible pages after 36.5 cutoff, no replacement after geometry',
                  criteria='print_stop primary and adaptive exploratory vs vote: correct up, wrong not up, p50 and total down; stop identical outputs',
                  max_bps=100,capacity_per_200=55,registration=False,
                  code={p.name:s.old.sha(p) for p in [*Path(__file__).parent.glob('*.py'),Path(my_policy32.__file__)]},
                  environment=dict(python=platform.python_version(),torch=str(torch.__version__),
                                   opencv=cv2.__version__,numpy=np.__version__,pillow=PIL.__version__),
                  independence='page keys and exact decoded pages/crops only; writers, transactions, templates unknown')
        first=root/('lock37-'+plan['selection36']+'.json')
        if first.exists():
            prior_plan=json.loads(first.read_text())
            for key in ('code','model','trained_sha','freeze','calibration','selection37','source37','source36'):
                c.require(prior_plan[key]==plan[key],'기존 37단계 고정 기록과 다릅니다. 같은 표본 재조정 금지')
            print('동일 고정 기준 재실행 · 새 평가로 집계하지 않음')
        else:
            s.save(root,first.stem,plan)
        print('37단계 계획 고정 · 추가 후보',len(new),'장 · 이전 표본 먼저 검산',flush=True)
        old=score(queues,read,stats,seen,net,trained,cal['threshold'],base)
        show('36.5 재현 일치',old)
        s.save(root,'replay-37-'+ident,dict(plan=plan,replay=old))
        fresh=score(q2,read,more,seen,net,trained,cal['threshold'])
        show('추가 표본',fresh)
        c.require(s.old.sha(s.old.L/'freeze.json')==pin,'실행 중 설정 변경')
        elapsed=perf_counter()-start
        result=dict(plan=plan,replay=old,fresh=fresh,combined_experiment_seconds=elapsed,
                    registration=False,independent_validation_claim=False)
        path=s.save(root,'comparison-37-'+ident,result)
        print('37단계 완료 · 비교 실험 전체(파일 선택 대기 포함) 초',round(elapsed,1))
        print('로컬 집계 · ~/credit33-results/'+path.name)
        return result

if __name__=='__main__':
    try:
        for stream in (sys.stdout,sys.stderr):
            if hasattr(stream,'reconfigure'):stream.reconfigure(errors='replace')
        root=Path.home()/'credit33-results'
        c.require(any(root.glob('external-36-*.json')) and any(root.glob('external-365-*.json')),
                  '홈 credit33-results 폴더에 36.4와 36.5의 원래 결과가 필요합니다.')
        run(picker.choose('632'),None,root)
    except c.Stop as exc:sys.exit('검사 중단 · '+str(exc))
    except Exception as exc:
        import traceback
        frame=traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit('중단 · '+type(exc).__name__+' · '+frame.name+' '+str(frame.lineno)+' · 경로와 원본 공유 금지')
