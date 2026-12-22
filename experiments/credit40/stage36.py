"""Locked comparison. No training, score thresholds, network, or raw output."""
import hashlib, json, os, sys, time, io
from pathlib import Path
from collections import Counter, defaultdict
from contextlib import ExitStack
from PIL import Image
import numpy as np
import credit33 as c
import stage35 as old
import schema632
import picker
import quality632 as quality

LIMIT = 512
PIN = '4cd1f24a390c2d4f2e6f06fea6e0e70d3242178de4542bea9b32c313ca0eb8de'
NOISE = '02d207d89b6512fd243f01fa58192734aa6209e120d8b0e97db70e236c65d0d6'
METHODS = ('noise','pad','vote')
SEED = b'credit36-632-v1/'
def digest(im):
    h=hashlib.sha256(str(im.size).encode())
    if im.width*im.height<=8_000_000:
        h.update(im.tobytes())
    else:
        for y in range(0,im.height,256):
            with im.crop((0,y,im.width,min(im.height,y+256))) as band:
                h.update(band.tobytes())
    return h.digest()

def prior(paths,expected=4132):
    pages,crops=set(),set()
    n=0
    # Keep stage35.py byte-identical. Use the same single-frame guard for
    # both sources; the historical stage35.pages accessed n_frames directly.
    with ExitStack() as stack:
        ims,rd=c.inventory(paths[0],'image',stack)
        labs,rl=c.inventory(paths[1],'label',stack)
        c.require(ims and ims.keys()==labs.keys(),'71301 원천과 라벨 쌍을 확인하세요.')
        keys=sorted(ims,key=lambda k:hashlib.sha256(('credit35-v1/'+k).encode()).digest())
        for i,k in enumerate(keys,1):
            raw=rd(ims[k])
            wh=c.size(raw)
            obj=json.loads(rl(labs[k]).decode('utf-8-sig'))
            rows=list(c.regions(obj,'71301',k,wh,{}))
            page,err=quality.load_image(lambda _:raw,None,wh)
            c.require(page is not None,'71301 이미지 검사 실패 · '+str(err))
            with page:
                d=digest(page)
                c.require(d not in pages,'71301 중복 페이지')
                pages.add(d)
                for box,text,_ in rows:
                    if 2<=len(c.number(text))<=8:
                        with page.crop(box) as crop:
                            crops.add(digest(crop))
                        n+=1
            if i==1 or i%100==0:print('페이지',i,'/',len(keys),flush=True)
    c.require(n==expected,'이전 71301의 대상 칸 수와 다릅니다.')
    return pages,crops

def label(raw):
    return schema632.parse(raw)

def sample(images,labels,read,stats=None):
    c.require(images.keys()==labels.keys() and images,'632 VS1과 VL1 파일명이 일치하지 않습니다.')
    chosen=[]
    issues=Counter()
    for i,k in enumerate(sorted(labels,key=lambda k:hashlib.sha256(SEED+k.encode()).digest()),1):
        if i==1 or i%200==0:
            print('라벨 검사',i,'· 선정 후보',len(chosen),flush=True)
        raw=read(labels[k])
        try:
            if stats is None: # Compatibility check for the 36.2 strict parser
                wh,boxes=label(raw)
                item=(k,hashlib.sha256(raw).digest()) if boxes else None
            else:
                info=quality.candidate(raw,stats)
                item=(k,hashlib.sha256(raw).digest(),*info) if info else None
        except c.Stop as e:
            issues[str(e)]+=1
            continue
        except (UnicodeError,json.JSONDecodeError):
            issues['632 진단 · JSON 문법 또는 인코딩 오류']+=1
            continue
        if item is not None:chosen.append(item)
        if len(chosen)==LIMIT:
            break
    if issues:
        print('632 진단 · 확인 필요한 라벨',sum(issues.values()),'장 · 예측 없음')
        for issue,count in issues.most_common(8):
            print(issue,'·',count,'장')
        raise c.Stop('표본을 임의 대체하지 않았습니다. 632 진단 문구만 확인하세요.')
    c.require(chosen,'대상 숫자 칸이 없습니다.')
    return chosen

def interval(rows):
    # Bootstrap page totals, preserving pairing and within-page dependence.
    if len(rows)<2:return None
    data=np.array(rows,dtype=np.int64)
    rng=np.random.default_rng(3601)
    sums=data[rng.integers(len(rows),size=(2000,len(rows)))].sum(axis=1)
    return np.percentile(100*sums[:,1]/sums[:,0],[2.5,97.5]).round(4).tolist()

def score(stream,reader,seen):
    pages,crops=seen
    added_pages=set()
    added_crops=set()
    totals=defaultdict(Counter)
    times=defaultdict(list)
    count,trans=Counter(),Counter()
    deltas=[]
    for i,(page,rows) in enumerate(stream,1):
        count['selected_pages']+=1
        count['selected_cells']+=len(rows)
        d=digest(page)
        if d in pages or d in added_pages:
            count['duplicate_pages']+=1
            count['excluded_page_cells']+=len(rows)
            continue
        added_pages.add(d)
        n=delta=0
        for box,y in rows:
            crop=page.crop(box)
            d=digest(crop)
            if d in crops or d in added_crops:
                count['repeated_crops']+=1
                continue
            added_crops.add(d)
            out=reader(np.asarray(crop))
            bucket='2-3' if len(y)<=3 else '4-5' if len(y)<=5 else '6-8'
            for name in METHODS:
                s,ms=out[name]
                for prefix in ('all',bucket):
                    k=prefix+'/'+name
                    totals[k][old.state(s,y)]+=1
                    totals[k]['edits']+=c.edits(y,s)
                    totals[k]['chars']+=len(y)
                    times[k].append(ms)
            a,b=out['noise'][0],out['vote'][0]
            trans[old.state(a,y)+'_'+old.state(b,y)]+=1
            n+=1
            delta+=int(b==y)-int(a==y)
        if n:deltas.append((n,delta))
    c.require(deltas,'중복을 제외하고 평가할 칸이 없습니다.')
    metrics={k:old.report(v,times[k]) for k,v in totals.items()}
    a,b=metrics['all/noise'],metrics['all/vote']
    n=a['n']
    c.require(n==sum(trans.values())==b['n']==count['selected_cells']-count['excluded_page_cells']-count['repeated_crops'],'집계 불일치')
    return dict(counts=count,pages=len(deltas),n=n,metrics=metrics,transitions=trans,
        delta_pp=100*(b['correct']-a['correct'])/n,paired_page_ci95_pp=interval(deltas),
        improved=b['correct']>a['correct'] and b['wrong']<=a['wrong'],
        registration=False,writer_independence_verified=False)

def check_reader():
    pin=old.sha(old.L/'freeze.json')
    c.require(old.sha(Path(old.__file__))==PIN,'35단계 코드가 변경됐습니다.')
    c.require(json.loads((old.L/'paired.json').read_text())['freeze']==pin,'33단계 모델 기록 확인 필요')
    policy,nets=old.frozen(old.M,old.L)
    c.require(policy['models']['noise']['sha256']==NOISE,'noise 모델 확인 필요')
    def read(gray):
        out,_,_=old.infer(nets,policy['threshold'],gray)
        return {k:out[k] for k in METHODS}
    return pin,read

def save(root,name,obj):
    dest=root/(name+'.json')
    with dest.open('x') as f:json.dump(obj,f,indent=2,allow_nan=False)
    return dest

def run(paths,previous,dest,expected=4132,check=False):
    dest.mkdir(mode=0o700,parents=True,exist_ok=True)
    with ExitStack() as stack:
        images,rd=c.inventory(paths[0],'image',stack)
        labels,rl=c.inventory(paths[1],'label',stack)
        stats=quality.audit()
        chosen=sample(images,labels,rl,stats)
        print('선정 전 라벨 진단',dict(stats['legacy_flags']),'· 숫자 없는 페이지',stats['scan']['no_numeric_text'],flush=True)
        print('숫자 기준 선정',dict(stats['selected']),'· 라벨 판정 불가',dict(stats['invalid_cells']),flush=True)
        print('632 대응 쌍',len(labels),'· 선정',len(chosen),'장',flush=True)
        if check:
            print('목록과 대상 라벨 검사만 완료 · 추론 없음')
            return
        print('71301 중복 비교 준비',flush=True)
        if previous is None:
            print('이어서 기존 71301 신청서 VS → VL',flush=True)
            previous=picker.choose('71301')
        seen=prior(previous,expected)
        pin,read=check_reader()
        ident=str(time.time_ns())
        plan=dict(version='36.4',quality_sha=old.sha(Path(quality.__file__)),
            eligible='first pages with 2-8 digit labels before geometry, no replacement',
            max_pixels=quality.MAX_PIXELS,selected_counts=dict(stats['selected']),geometry='unique spatial pairs <=2px per edge, outward integer crop',dataset='632 Validation',scope='supplied 2-8 digit boxes',limit=LIMIT,
            selection=SEED.decode(),selected=len(chosen),baseline='noise',candidate='vote',
            criterion='correct increases and wrong does not increase',recalibration=False,
            selection_digest=hashlib.sha256(b''.join(hashlib.sha256(k.encode()).digest()+h for k,h,*_ in chosen)).hexdigest(),
            schema632_sha=old.sha(Path(schema632.__file__)),stage35_sha=PIN,stage36_sha=old.sha(Path(__file__)),model=NOISE,stage33_freeze=pin)
        save(dest,'plan-36-'+ident,plan)
        print('목록과 기준 고정 · 재보정 없음',flush=True)
        # Frozen in memory: the exact parsed labels selected above, never reloaded or sampled again.
        try:
            result=score(quality.checked_pages(chosen,images,rd,stats),read,seen)
            quality.reconcile(result,stats)
        except c.Stop:
            save(dest,'audit-36-'+ident,stats)
            print('품질 진단',dict(stats['invalid_cells']),dict(stats['failed_pages']))
            raise
        c.require(old.sha(old.L/'freeze.json')==pin,'평가 도중 모델 기록 변경')
        result.update(stage=36,plan=plan)
        path=save(dest,'external-36-'+ident,result)
        print('36단계 · 632 비교',result['pages'],'장',result['n'],'칸',dict(result['counts']))
        for k in METHODS:
            v=result['metrics']['all/'+k]
            print(k,'정답',v['correct'],'오기입',v['wrong'],'보류',v['hold'],'CER',format(v['cer'],'.2%'),'p50 ms',v['p50_ms'])
        print('noise → vote',dict(result['transitions']))
        print('정답률 차이 %p',round(result['delta_pp'],3),'페이지 부트스트랩 95%',result['paired_page_ci95_pp'])
        balance=result['balance']
        print('품질 검산 · 대상',balance['targets'],'= 채점',balance['scored'],
              '+ 중복',balance['duplicates'],'+ 판정 불가',balance['unscorable'])
        print('판정 불가 사유',dict(stats['invalid_cells']),'· 원본 확인 3200만 픽셀 초과',stats['selected']['large_header_verified'],'장')
        print('채점분 개선',result['improved'],'· 판정 불가 최악 조건에서도 개선',result['robust_improvement'],'· 자동 등록 없음')
        print('로컬 집계 · ~/credit33-results/'+path.name)
        return result

def main():
    os.umask(0o077)
    root=Path.home()/'Downloads'
    check='--check' in sys.argv
    print('먼저 632 Validation VS1 → VL1',flush=True)
    pair=c.find_pair(root,'632') if '--auto' in sys.argv else picker.choose('632')
    previous=None
    if not check and '--auto' in sys.argv:
        print('이어서 기존 71301 신청서 VS → VL',flush=True)
        previous=c.find_pair(root,'71301',pick='--auto' not in sys.argv)
    run(pair,previous,Path.home()/'credit33-results',check=check)

if __name__=='__main__':
    try: main()
    except c.Stop as e:sys.exit('검사 중단 · '+str(e))
    except Exception as e:
        import traceback
        frame=traceback.extract_tb(e.__traceback__)[-1]
        sys.exit('검사 미완료 · '+type(e).__name__+' · '+frame.name+' '+str(frame.lineno)+' · 개인 경로와 원본은 공유하지 마세요.')
