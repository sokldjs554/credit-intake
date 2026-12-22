"""Read-only 36.4 follow-up. Match selection against a local report. No OCR or image export."""
from pathlib import Path
from collections import Counter, defaultdict
from contextlib import ExitStack
import hashlib, io, json, sys, time, warnings
from PIL import Image
import stage36 as s
from stage36 import c, picker, quality

def relation(raw,label,ori):
    if raw==label:return 'same'
    if raw[::-1]==label:
        return 'swap_exif' if ori in (5,6,7,8) else 'swap_other'
    if max(abs(a-b) for a,b in zip(raw,label))<=2:return 'near_2px'
    def close(a,b):
        x,y=a[0]*b[1],a[1]*b[0]
        return abs(x-y)*1000<=5*max(x,y)
    if close(raw,label):return 'scale_up' if raw[0]>label[0] else 'scale_down'
    if close(raw[::-1],label):return 'swap_scale'
    return 'other_ratio'

def inspect(data,wh):
    with Image.open(io.BytesIO(data),formats=['PNG','JPEG']) as im:
        try:
            ori=im.getexif().get(274)
            if type(ori)!=int or ori not in range(1,9):ori=None
        except Exception:
            ori=None
        multi=getattr(im,'n_frames',1)!=1 or getattr(im,'is_animated',False)
        return relation(im.size,wh,ori),ori,multi

def prior_report(root,chosen):
    digest=hashlib.sha256(b''.join(hashlib.sha256(k.encode()).digest()+h for k,h,*_ in chosen)).hexdigest()
    sig={k:hashlib.sha256(Path(mod.__file__).read_bytes()).hexdigest() for k,mod in
         [('stage36_sha',s),('schema632_sha',s.schema632),('quality_sha',quality)]}
    for f in sorted(root.glob('external-36-*.json'),reverse=True):
        try:
            r=json.loads(f.read_text(encoding='utf-8-sig'))
            p=r['plan']
            if (p['version']=='36.4' and p['selection_digest']==digest and p['selected']==len(chosen)
                and all(p[k]==v for k,v in sig.items())):
                return r
        except (ValueError,KeyError,TypeError,OSError):
            continue
    raise c.Stop('36.4 결과와 표본이 일치하지 않습니다. 기존 결과 파일과 같은 632 ZIP 두 개를 확인하세요.')

def run(pair,root):
    with ExitStack() as stack:
        images,read=c.inventory(pair[0],'image',stack)
        labs,rl=c.inventory(pair[1],'label',stack)
        stats=quality.audit()
        chosen=s.sample(images,labs,rl,stats)
        old=prior_report(root,chosen)
        print('36.4 표본과 코드 일치 · OCR 미실행',flush=True)
        counts=defaultdict(Counter)
        def add(k,n):
            counts[k]['pages']+=1
            counts[k]['cells']+=n
        for i,(key,_,wh,rows,_) in enumerate(chosen,1):
            if i==1 or i%50==0 or i==len(chosen):print('크기 확인',i,'/',len(chosen),flush=True)
            if not rows:continue
            n=len(rows)
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                rel,ori,multi=inspect(read(images[key]),wh)
            if rel!='same':
                add(rel,n)
                if multi:add('multi_among_mismatches',n)
                if ori in (5,6,7,8):add('exif_axis_swap_among_mismatches',n)
            elif multi:add('multi_frame',n)
            else:
                add('same_single',n)
                if ori in (2,3,4,5,6,7,8):add('orientation_flag_among_same',n)
        diff=sum(counts[k]['cells'] for k in ('swap_exif','swap_other','near_2px','scale_up','scale_down','swap_scale','other_ratio'))
        invalid=+stats['invalid_cells']
        invalid['dimension_mismatch']+=diff
        invalid['multi_frame']+=counts['multi_frame']['cells']
        c.require(+invalid==Counter(old['quality']['invalid_cells']) and
                  counts['same_single']['cells']==old['counts']['selected_cells'] and
                  counts['same_single']['pages']==old['counts']['selected_pages'] and
                  stats['selected']['numeric_cells']==old['balance']['targets'],
                  '이전 집계와 불일치 · 같은 원본과 라벨인지 확인하세요. 진단 결과를 저장하지 않았습니다.')
        result=dict(version='36.4-audit',matched_selection=True,matched_counts=True,
                    pages=len(chosen),dimension_mismatch=diff,groups={k:dict(v) for k,v in counts.items() if v})
        with (root/('size-audit-'+str(time.time_ns())+'.json')).open('x',encoding='utf-8') as f:
            json.dump(result,f,indent=2)
        print('크기 진단 · 기존 집계 일치 · 크기 불일치',diff,'칸')
        for k,v in sorted(result['groups'].items()):
            print(k,v['pages'],'장',v['cells'],'칸')
        print('진단 완료 · 기존 결과 유지 · 자동 회전 및 재채점 없음')
        return result

if __name__=='__main__':
    try:
        for stream in (sys.stdout,sys.stderr):
            if hasattr(stream,'reconfigure'):stream.reconfigure(errors='replace')
        root=Path.home()/'credit33-results'
        c.require(any(root.glob('external-36-*.json')),'기존 36.4 결과를 credit33-results에서 찾지 못했습니다.')
        run(picker.choose('632'),root)
    except c.Stop as e:sys.exit('진단 중단 · '+str(e))
    except Exception as e:sys.exit('진단 중단 · '+type(e).__name__+' · 경로와 원본은 공유하지 마세요.')
