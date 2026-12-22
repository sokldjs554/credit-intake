"""Post-audit follow-up. Same boxes, no relabelling, no threshold fitting or OCR-guided rotation."""
import hashlib, io, json, sys, time, warnings
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
from PIL import Image
import numpy as np
import audit36 as audit
from audit36 import s, c, quality, picker

TRANSPOSE={5:Image.Transpose.TRANSPOSE,6:Image.Transpose.ROTATE_270,
           7:Image.Transpose.TRANSVERSE,8:Image.Transpose.ROTATE_90}

def classify(data, size):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',UserWarning)
        relation,tag,multi=audit.inspect(data,size)
    if multi:return 'multi_frame',tag,relation
    if relation=='same':return 'original',tag,relation
    if relation=='swap_exif' and tag in TRANSPOSE:return 'exif',tag,relation
    return 'dimension_mismatch',tag,relation

def orient(data,wh,tag):
    with Image.open(io.BytesIO(data),formats=['JPEG','PNG']) as im:
        c.require(tag in TRANSPOSE and im.size!=wh and im.size[::-1]==wh and
                  im.width*im.height<=quality.MAX_PIXELS and
                  getattr(im,'n_frames',1)==1 and not getattr(im,'is_animated',False)
                  and im.getexif().get(274)==tag,'방향·프레임 확인 실패')
        with im.convert('L') as gray:
            page=gray.transpose(TRANSPOSE[tag])
        c.require(page.size==wh,'방향 변경 후 크기 불일치')
        return page

class Summary:
    def __init__(self):
        self.counts=defaultdict(Counter)
        self.ms=defaultdict(list)
        self.changes=Counter()
        self.deltas=[]
    def page(self,records):
        if not records:return
        delta=0
        for y,out in records:
            for name in s.METHODS:
                pred,ms=out[name]
                bucket='2-3' if len(y)<=3 else '4-5' if len(y)<=5 else '6-8'
                for key in ('all/'+name,bucket+'/'+name):
                    a=self.counts[key]
                    a[s.old.state(pred,y)]+=1
                    a['edits']+=c.edits(y,pred)
                    a['chars']+=len(y)
                    self.ms[key].append(ms)
            a,b=out['noise'][0],out['vote'][0]
            self.changes[s.old.state(a,y)+'_'+s.old.state(b,y)]+=1
            delta+=int(b==y)-int(a==y)
        self.deltas.append((len(records),delta))
    def report(self):
        if not self.deltas:return dict(pages=0,n=0)
        m={k:s.old.report(v,self.ms[k]) for k,v in self.counts.items()}
        a,b=m['all/noise'],m['all/vote']
        n=a['n']
        c.require(n==sum(self.changes.values())==sum(r[0] for r in self.deltas),'집계 불일치')
        return dict(pages=len(self.deltas),n=n,metrics=m,transitions=self.changes,
                    delta_pp=100*(b['correct']-a['correct'])/n,paired_page_ci95_pp=s.interval(self.deltas),
                    improved=b['correct']>a['correct'] and b['wrong']<=a['wrong'])

def replay_matches(r,old):
    def stable(d):
        return [{k:d.get(k) for k in ('pages','n','transitions')},
                {k:{i:t for i,t in v.items() if i!='p50_ms'} for k,v in d.get('metrics',{}).items()}]
    return stable(r)==stable(old)

def mark(stats,reason,n):
    stats['failed_pages'][reason]+=1
    stats['invalid_cells'][reason]+=n

def prepare(chosen,images,read,stats,ref):
    queues={'original':[],'exif':[]}
    prev=+stats['invalid_cells']
    flags=Counter()
    sha=hashlib.sha256()
    for i,(k,_,wh,rows,n) in enumerate(chosen,1):
        if i==1 or i%50==0 or i==len(chosen):print('방향 검사',i,'/',len(chosen),flush=True)
        if not rows:
            stats['failed_pages']['no_usable_region']+=1
            continue
        data=read(images[k])
        h=hashlib.sha256(data).digest()
        sha.update(h)
        group,tag,rel=classify(data,wh)
        if rel!='same':prev['dimension_mismatch']+=len(rows)
        elif group=='multi_frame':prev['multi_frame']+=len(rows)
        if group not in queues:
            mark(stats,group,len(rows))
            continue
        flagged=group=='original' and tag in range(2,9)
        if flagged:flags['same_size_orientation_cells']+=len(rows)
        if group=='exif':flags['tag_'+str(tag)+'_cells']+=len(rows)
        queues[group].append((images[k],wh,rows,tag,h,flagged))
    c.require(prev==Counter(ref['quality']['invalid_cells']) and
              ref['balance']['targets']==stats['selected']['numeric_cells'] and
              len(queues['original'])==ref['counts']['selected_pages'] and
              sum(len(v[2]) for v in queues['original'])==ref['counts']['selected_cells'],
              '이전 36.4 표본 집계와 불일치 · 동일 ZIP인지 확인하세요.')
    return queues,flags,sha.hexdigest()

def evaluate(queues,read,seen,predict,stats,ref):
    pages,crops=seen
    counts=Counter()
    total,unflagged=Summary(),Summary()
    groups={}
    for group in ('original','exif'):
        summary=Summary()
        items=queues[group]
        for i,(member,wh,rows,tag,h,flagged) in enumerate(items,1):
            if i==1 or i%25==0 or i==len(items):print(group,i,'/',len(items),flush=True)
            data=read(member)
            c.require(hashlib.sha256(data).digest()==h,'검사 중 이미지 변경')
            if group=='original':
                page,err=quality.load_image(lambda _:data,None,wh)
                c.require(page is not None,'36.4 원본 재현 실패')
            else:
                try:page=orient(data,wh,tag)
                except (OSError,ValueError,MemoryError,EOFError,SyntaxError,Image.DecompressionBombError):
                    mark(stats,'exif_decode_failure',len(rows))
                    continue
            with page:
                counts['selected_pages']+=1
                counts['selected_cells']+=len(rows)
                d=s.digest(page)
                if d in pages:
                    counts['duplicate_pages']+=1
                    counts['excluded_page_cells']+=len(rows)
                    continue
                pages.add(d)
                records=[]
                for box,y in rows:
                    with page.crop(box) as crop:
                        d=s.digest(crop)
                        if d in crops:
                            counts['repeated_crops']+=1
                            continue
                        crops.add(d)
                        records.append((y,predict(np.asarray(crop))))
                summary.page(records)
                total.page(records)
                if not flagged:unflagged.page(records)
        groups[group]=summary.report()
        if group=='original':
            c.require(replay_matches(groups[group],ref),'36.4 원래 채점분과 결과 불일치 · 확장 집계 중단')
            print('36.4 기존 채점분 집계 일치 · 시간 제외',flush=True)
    result=total.report()
    c.require(result['n']==sum(r['n'] for r in groups.values()),'그룹 합계 불일치')
    result.update(counts=counts,groups=groups,excluding_same_size_flag=unflagged.report(),
                  registration=False,writer_independence_verified=False,replay_matches=True)
    quality.reconcile(result,stats)
    return result

def show(name,r):
    print(name,r['pages'],'장',r['n'],'칸')
    if not r['n']:return
    for key in s.METHODS:
        v=r['metrics']['all/'+key]
        print(key,'정답',v['correct'],'오기입',v['wrong'],'보류',v['hold'],'CER',format(v['cer'],'.2%'),'p50 ms',v['p50_ms'])
    print('noise → vote',dict(r['transitions']))
    print('정답률 차이 %p',round(r['delta_pp'],3),'페이지 부트스트랩 95%',r['paired_page_ci95_pp'])

def run(pair,previous,root,expected=4132):
    with ExitStack() as stack:
        images,read=c.inventory(pair[0],'image',stack)
        labs,rl=c.inventory(pair[1],'label',stack)
        stats=quality.audit()
        chosen=s.sample(images,labs,rl,stats)
        ref=audit.prior_report(root,chosen)
        pin,infer=s.check_reader()
        old=ref['plan']
        c.require(old['stage33_freeze']==pin and old['model']==s.NOISE and old['stage35_sha']==s.PIN,
                  '기존 모델과 실행 기록 불일치')
        print('36.4 표본·코드·모델 확인 · 다음은 71301 신청서 VS → VL',flush=True)
        if previous is None:previous=picker.choose('71301')
        seen=s.prior(previous,expected)
        queues,flags,imagehash=prepare(chosen,images,read,stats,ref)
        sizes={k:sum(len(row[2]) for row in v) for k,v in queues.items()}
        print('중복 검사 전 후보',sizes,'· 방향 태그',dict(flags))
        plan=dict(version='36.5',kind='post-audit reanalysis',original_plan=old,source_digest=imagehash,
                  exif_sha=s.old.sha(Path(__file__)),audit_sha=s.old.sha(Path(audit.__file__)),
                  order=['original','exif'],candidates=sizes,flags=flags,
                  rule='unchanged size kept as stored; single frame + exact swap + EXIF 5-8 only',
                  criterion=old['criterion'],recalibration=False)
        ident=str(time.time_ns())
        s.save(root,'plan-365-'+ident,plan)
        print('36.5 기준 고정 · OCR로 방향 선택 안 함 · 재보정 없음',flush=True)
        result=evaluate(queues,read,seen,infer,stats,ref)
        c.require(s.old.sha(s.old.L/'freeze.json')==pin,'모델 기록 변경')
        result.update(stage='36.5',plan=plan)
        path=s.save(root,'external-365-'+ident,result)
        print('36.5 비교 · 36.4 원래 채점분 재현 성공')
        for k in ('original','exif'):show(k,result['groups'][k])
        show('합산',result)
        show('동일 크기 방향 태그 제외 시',result['excluding_same_size_flag'])
        print('품질 검산',result['balance'],'판정 불가',dict(stats['invalid_cells']))
        print('채점분 개선',result['improved'],'판정 불가 최악 조건에서도 개선',result['robust_improvement'])
        print('로컬 집계 · ~/credit33-results/'+path.name)
        return result

if __name__=='__main__':
    try:
        for stream in (sys.stdout,sys.stderr):
            if hasattr(stream,'reconfigure'):stream.reconfigure(errors='replace')
        root=Path.home()/'credit33-results'
        c.require(any(root.glob('external-36-*.json')),'홈 폴더 credit33-results에서 36.4 결과를 찾지 못했습니다.')
        run(picker.choose('632'),None,root)
    except c.Stop as e:sys.exit('검사 중단 · '+str(e))
    except Exception as e:
        import traceback
        frame=traceback.extract_tb(e.__traceback__)[-1]
        sys.exit('검사 미완료 · '+type(e).__name__+' · '+frame.name+' '+str(frame.lineno)+' · 원본과 경로 공유 금지')
