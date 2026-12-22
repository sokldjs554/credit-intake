"""Local Validation ZIP checks for AI Hub 71301 / 632. No network or row export."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import struct
import subprocess
import sys
import time
import unicodedata
import zipfile

SPECS = {
    '71301': (('VS_금융_1.은행_1-2.신청서.zip',397242,399118668),
              ('VL_금융_1.은행_1-2.신청서;.Zip',575247,1376122)),
    '632': (('VS1.zip',575016,31489716025),('VL1;.zip',575015,631918816))
}
class Stop(Exception):
    pass

def require(cond, reason):
    if not cond:
        raise Stop(reason)

def norm(s):
    return unicodedata.normalize('NFC',s).casefold()

def packname(s):
    s=norm(s).strip().rstrip(';')
    s=re.sub(r'\.zip$', '',s)
    s=re.sub(r'\s*(?:\(\d+\)| \d+)$','',s)
    return re.sub(r'[\s;]+','',s)

def training(p):
    return any(re.match(r'^(?:t[sl](?:_|\d)|(?:\d+[. _-]*)?training(?:$|[. _-]))',norm(part)) for part in p.parts)

def choose_path(name,key):
    title=f'{name[:2]} · 검증용 {"원천 이미지" if name.startswith("VS") else "라벨"} ZIP 선택 (공개 파일 번호 {key})'
    print(title,flush=True)
    if sys.platform=='darwin' and shutil.which('osascript'):
        command='POSIX path of (choose file with prompt "'+title+'")'
        result=subprocess.run(['osascript','-e',command],capture_output=True)
        if result.returncode==0:
            return Path(result.stdout.decode('utf-8').rstrip('\n'))
        if b'-128' in result.stderr:
            raise Stop('파일 선택을 취소했습니다.')
    import shlex
    require(sys.stdin.isatty(),'파일 선택 창을 열 수 없습니다. --vs와 --vl로 각각 지정하세요.')
    value=input('해당 ZIP 또는 압축을 푼 폴더를 터미널에 끌어 놓고 Enter를 누르세요. ').strip()
    require(value,'입력된 경로가 없습니다.')
    if Path(value).expanduser().exists():
        return Path(value).expanduser()
    tokens=shlex.split(value)
    require(len(tokens)==1,'파일 하나씩 선택하세요.')
    return Path(tokens[0]).expanduser()

def scan(root,targets):
    # Search by official stem only. Never read unrelated files or follow links.
    pending=[(root,0)]
    while pending:
        folder,depth=pending.pop()
        try:
            with os.scandir(folder) as entries:
                for e in entries:
                    if e.name.startswith('.') or e.is_symlink():
                        continue
                    p=Path(e.path)
                    if training(p) or p.suffix.lower() in ('.app','.photoslibrary','.download','.part','.crdownload'):
                        continue
                    if packname(e.name) in targets:
                        if e.is_dir() or (e.is_file() and p.suffix.lower()=='.zip'):
                            yield p
                    elif depth<7 and e.is_dir():
                        pending.append((p,depth+1))
        except (PermissionError,FileNotFoundError):
            if folder==root:
                raise Stop('폴더 접근 권한이 없습니다. --pick으로 두 ZIP을 직접 선택하세요.')

def find_pair(root,ds,vs=None,vl=None,pick=False):
    specs=SPECS[ds]
    require(not(pick and (vs or vl)), '--pick은 --vs, --vl과 따로 사용하세요.')
    selected=[vs,vl]
    if not pick and not all(selected):
        require(root.is_dir(), '자료 폴더를 찾지 못했습니다. --pick으로 직접 선택하세요.')
        names={packname(s[0]) for s in specs}
        entries=list(scan(root,names))
    found=[]
    errors=[]
    for j,(name,key,expected) in enumerate(specs):
        if pick:
            p=choose_path(name,key)
        elif selected[j]:
            p=selected[j].expanduser()
        else:
            matches=[x for x in entries if packname(x.name)==packname(name)]
            if len(matches)!=1:
                errors.append(f'{"누락" if not matches else "중복"} · {name} (공개 파일 번호 {key})')
                continue
            p=matches[0]
        require(not p.is_symlink() and (p.is_dir() or p.is_file()),'선택한 파일 또는 폴더를 확인하세요.')
        require(not training(p.resolve()),'Training 자료는 사용할 수 없습니다. Validation 폴더에서 선택하세요.')
        require(not p.name.lower().endswith(('.part','.crdownload','.download')), '다운로드가 아직 완료되지 않았습니다.')
        role=name[:2]
        require(not norm(p.name).startswith('vl' if j==0 else 'vs'), '선택 순서는 VS 원천, VL 라벨입니다.')
        require(packname(p.name)==packname(name) or (p.is_file() and p.stat().st_size==expected),
                f'{role} 파일 명칭과 용량이 모두 기존 목록과 다릅니다. Validation의 공개 파일 번호 {key}를 확인하세요.')
        if p.is_file() and p.stat().st_size!=expected:
            print(f'참고 · {role} 용량이 기존 목록과 다릅니다. 버전과 다운로드 완료 여부를 확인하세요.')
        found.append(p)
        print(f'{role} 선택 완료 · 공개 파일 번호 {key}')
    if errors:
        print('Training(TS, TL)은 검사에서 제외합니다. 개인 API 키는 필요하지 않습니다.')
        raise Stop(' / '.join(errors)+' · --pick으로 ZIP을 직접 선택하세요.')
    return found

def base(s):
    return re.sub(r'\.(png|jpe?g)$','',re.sub(r'\.json$','',norm(s)))

def inventory(path,kind,stack):
    limit=(96 if kind=='image' else 16)*1024*1024
    formats=('.png','.jpg','.jpeg') if kind=='image' else ('.json',)
    members={}
    if path.is_dir():
        items=((p.relative_to(path).as_posix(),p) for p in path.rglob('*') if p.is_file())
        def read(p):
            require(not p.is_symlink() and path.resolve() in p.resolve().parents and p.stat().st_size<=limit,'파일 경로 또는 크기 오류')
            return p.read_bytes()
    else:
        z=stack.enter_context(zipfile.ZipFile(path))
        items=((x.filename,x) for x in z.infolist() if not x.is_dir())
        def read(info):
            require(0 < info.file_size<=limit and not info.flag_bits&1,'암호화 또는 파일 크기 오류')
            return z.read(info)
    for name,item in items:
        parts=name.replace('\\','/').split('/')
        if '__MACOSX' in parts or parts[-1].startswith('.'):
            continue
        require(not any(norm(p) in ('training','1_training','1. training') for p in parts), '학습용 폴더가 포함되어 중단합니다.')
        require(not parts[-1].lower().endswith('.zip'), '중첩 ZIP입니다. 내부 Validation 쌍만 따로 선택하세요.')
        if not parts[-1].lower().endswith(formats):
            continue
        key=base(parts[-1])
        require(key and key not in members, '같은 기본 파일명이 중복됩니다. 원천·라벨 ZIP 구성을 확인하세요.')
        members[key]=item
    require(members,'이미지 또는 JSON 항목을 찾지 못했습니다.')
    return members, read

def size(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n') and data[12:16]==b'IHDR':
        return struct.unpack('>II',data[16:24])
    if data[:2]==b'\xff\xd8':
        pos=2
        while pos<len(data) and data[pos]==255:
            while pos<len(data) and data[pos]==255:
                pos+=1
            code=data[pos]
            length=int.from_bytes(data[pos+1:pos+3],'big')
            if length<2 or code in (217,218):
                break
            if code in (192,193,194,195,197,198,199,201,202,203,205,206,207):
                h,w=struct.unpack('>HH',data[pos+4:pos+8])
                return w,h
            pos+=length+1
    raise Stop('PNG/JPEG 이미지 헤더를 확인하세요.')

def number(s):
    s=s.strip() if isinstance(s,str) else ''
    return s.replace(',','') if re.fullmatch(r'[0-9]+|[1-9][0-9]{0,2}(?:,[0-9]{3})+',s) else ''

def regions(label,ds,key,wh,style_map):
    obj=label['Dataset']
    if ds=='71301':
        require(obj['identifier']=='IMG_OCR_6_F','71301 금융 JSON 형식이 아닙니다.')
        meta,rows=label['Images'],label['bbox']
        if 'identifier' in meta:
            require(base(meta['identifier'])==key,'이미지 식별자 불일치')
    else:
        meta,rows=obj['images'],obj['annotations']
    w,h=wh
    require((meta['width'],meta['height'])==wh and 0<w*h<=32000000 and w>0 and h>0,'이미지와 라벨 크기 불일치 또는 지원 크기 초과')
    require(isinstance(rows,list) and rows,'빈 주석 또는 스키마 오류')
    seen=set()
    for item in rows:
        if ds=='71301':
            xs,ys=item['x'],item['y']
            box=(min(xs),min(ys),max(xs),max(ys))
            text,style=item['data'],'unspecified'
        else:
            poly,b=item['polygon'],item['bbox']
            xs,ys=poly['points'][::2],poly['points'][1::2]
            x,y=b['x'],b['y']
            box=x,y,x+b['width'],y+b['height']
            text,style=poly['text'],style_map.get(str(poly['type']),'unspecified')
        require(len(xs)==len(ys)==4 and len(set(zip(xs,ys)))==4 and
                all(type(v) is int for v in [*xs,*ys,*box]),'모서리 좌표 형식 오류')
        x,y,r,d=box
        bounds=min(xs),min(ys),max(xs),max(ys)
        require(0<=x<r<=w and 0<=y<d<=h and 0<=min(xs)<=max(xs)<=w and
                0<=min(ys)<=max(ys)<=h and all(abs(i-j)<=2 for i,j in zip(box,bounds)),'좌표가 원본 범위를 벗어나거나 영역이 불일치합니다.')
        require(box not in seen,'같은 페이지에 중복 영역이 있습니다.')
        seen.add(box)
        yield box,text,style

def edits(s,t):
    prev=list(range(len(t)+1))
    for i,a in enumerate(s,1):
        cur=[i]
        for j,b in enumerate(t,1):
            cur.append(min(prev[j]+1,cur[-1]+1,prev[j-1]+(a!=b)))
        prev=cur
    return prev[-1]

def tesseract(crop):
    from PIL import ImageOps
    start=time.perf_counter()
    buf=io.BytesIO()
    ImageOps.expand(crop,border=16,fill=255).save(buf,format='PNG')
    p=subprocess.run(['tesseract','stdin','stdout','-l','eng','--psm','7'],
           input=buf.getvalue(),capture_output=True,timeout=30,env=dict(os.environ,OMP_THREAD_LIMIT='1'))
    require(p.returncode==0,'Tesseract 실행 실패. 영문 언어 팩과 설치 상태를 확인하세요.')
    return number(p.stdout.decode()),(time.perf_counter()-start)*1000

def readers(args):
    if not args.ocr and not args.v30:
        return None,{}
    from PIL import Image
    engines={}
    versions={}
    if args.ocr:
        require(shutil.which('tesseract'),'Tesseract가 없습니다. 설치 후 --ocr로 재실행하세요.')
        versions['tesseract']=subprocess.check_output(['tesseract','--version'],stderr=subprocess.DEVNULL).decode().splitlines()[0].split()[-1]
        engines['print']=tesseract
    if args.v30:
        # For a trusted local v30 checkout with private models regenerated by tools/transfer.sh.
        repo,run=[p.resolve() for p in args.v30]
        require(all((run/d).is_file() for d in ('logs/freeze.json','models/res.pt','models/rawaug.pt')) and (repo/'credit29/reader.py').is_file(),'v30 경로 또는 비공개 학습 산출물이 없습니다.')
        import numpy as np
        sys.path.insert(0,str(repo))
        from credit29.reader import frozen,predict
        old=Path.cwd()
        try:
            os.chdir(repo)
            policy,nets=frozen(run/'models',run/'logs')
            require(policy['pair']==['res','rawaug'] and policy['decoder']=='beam','v30 모델 선택 구성이 다릅니다.')
            versions['same_freeze_as_v30']=policy==json.loads((repo/'records/29/freeze.json').read_text())
            versions['freeze_sha256']=sha256((run/'logs/freeze.json').read_bytes()).hexdigest()
        finally:
            os.chdir(old)
        engines['v30']=lambda crop:predict(np.asarray(crop),nets,policy)
    def infer(crop):
        result={}
        if 'print' in engines:
            result['print']=engines['print'](crop)
        if 'v30' in engines:
            result.update(engines['v30'](crop))
        return result
    return infer,versions

def evaluate(paths,ds,infer=None,style_map=None,observe=None):
    counts=Counter()
    agg=defaultdict(Counter)
    times=defaultdict(list)
    seen=set()
    with ExitStack() as stack:
        ims,read_image=inventory(paths[0],'image',stack)
        labels,read_label=inventory(paths[1],'label',stack)
        print(f'원천 {len(ims)}장 · 라벨 {len(labels)}개 · 파일명 일치 {len(ims.keys()&labels.keys())}쌍',flush=True)
        require(ims.keys()==labels.keys(),'파일명이 일대일로 대응하지 않습니다. 같은 Validation 쌍을 확인하세요.')
        for i,k in enumerate(sorted(ims),1):
            data=read_image(ims[k])
            obj=json.loads(read_label(labels[k]).decode('utf-8-sig'))
            wh=size(data)
            cells=list(regions(obj,ds,k,wh,style_map or {}))
            if infer:
                from PIL import Image
                with Image.open(io.BytesIO(data),formats=['PNG','JPEG']) as im:
                    require(im.size==wh and im.n_frames==1,'다중 프레임 또는 크기 오류')
                    page=im.convert('L')
                digest=sha256(str(wh).encode()+page.tobytes()).digest()
            else:
                digest=sha256(data).digest()
            require(digest not in seen,'중복 이미지가 있습니다. 평가를 중단합니다.')
            seen.add(digest)
            counts['pages']+=1
            for box,text,style in cells:
                counts['boxes']+=1
                if not isinstance(text,str) or not text.strip() or '*' in text:
                    counts['masked_or_empty']+=1
                    continue
                y=number(text)
                if not 2<=len(y)<=8:
                    counts['out_of_scope']+=1
                    continue
                counts['eligible']+=1
                counts[style]+=1
                if infer:
                    results=infer(page.crop(box))
                    if observe:
                        observe({m:('hold' if not text else 'correct' if y==text else 'wrong') for m,(text,_) in results.items()})
                    for model,(hyp,ms) in results.items():
                        for key in ('all/'+model,style+'/'+model):
                            a=agg[key]
                            a['hold' if not hyp else 'correct' if hyp==y else 'wrong']+=1
                            a['edits']+=edits(y,hyp)
                            a['chars']+=len(y)
                            times[key].append(ms)
            if i==1 or i%100==0 or i==len(ims):
                print(f'{i}/{len(ims)}장 확인 · 대상 숫자 {counts["eligible"]}칸',flush=True)
    metrics={}
    for key,a in agg.items():
        n=len(times[key])
        passed=n-a['hold']
        metrics[key]=dict(n=n,correct=a['correct'],wrong=a['wrong'],hold=a['hold'],
                         exact_rate=a['correct']/n,cer=a['edits']/a['chars'],
                         risk=a['wrong']/passed if passed else None,
                         p50_crop_ms=round(statistics.median(times[key]),4))
    return dict(stage=33,dataset=ds,scope='numeric_ocr_at_supplied_boxes',mode='inference' if infer else 'check',
                duplicate_check='decoded_gray' if infer else 'file_bytes',counts=counts,metrics=metrics,
                registration=False,independent_writer_verified=False)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dataset',choices=['71301','632'],default='71301',nargs='?')
    p.add_argument('--dir',type=Path,default=Path.home()/'Downloads')
    p.add_argument('--vs',type=Path,help='Validation 원천 ZIP 또는 폴더')
    p.add_argument('--vl',type=Path,help='Validation 라벨 ZIP 또는 폴더')
    p.add_argument('--pick',action='store_true',help='맥에서 VS와 VL 파일 직접 선택')
    p.add_argument('--ocr',action='store_true')
    p.add_argument('--v30',type=Path,nargs=2,metavar=('REPO','RUN'))
    p.add_argument('--styles',type=Path)
    args=p.parse_args()
    os.umask(0o077)
    print('33단계 · 로컬 검사 · AI Hub',args.dataset,'· 외부 전송 없음')
    pair=find_pair(args.dir.expanduser(),args.dataset,args.vs,args.vl,args.pick)
    styles={}
    if args.styles:
        styles=json.loads(args.styles.read_text(encoding='utf8'))['type_map']
        require(args.dataset=='632' and isinstance(styles,dict) and set(styles.values())<={'hand','print'},'632의 확인된 필체 코드표만 사용하세요.')
    infer,versions=readers(args)
    record=evaluate(pair,args.dataset,infer,styles)
    record['versions']=versions
    record['tool_sha256']=sha256(Path(__file__).read_bytes()).hexdigest()
    dest=Path.home()/'credit33-results'
    dest.mkdir(mode=0o700,exist_ok=True)
    content=json.dumps(record,ensure_ascii=False,indent=2,allow_nan=False).encode()
    file=dest/('summary-'+args.dataset+'-'+record['mode']+'-'+sha256(content).hexdigest()[:10]+'.json')
    if not file.exists():
        with file.open('xb') as f:
            f.write(content)
    require(file.read_bytes()==content,'기존 결과 파일이 달라 저장하지 않았습니다.')
    print('집계 저장 · ~/credit33-results/'+file.name)
    if not record['counts']['eligible']:
        print('유효한 숫자 칸이 없어 성능을 계산할 수 없습니다.')
    elif not infer:
        print('사전 검사 완료 · 원본과 라벨 검사만 수행했습니다. OCR 미실행.')
    for key,m in record['metrics'].items():
        if key.startswith('all/'):
            print(key,'정답',m['correct'],'오기입',m['wrong'],'보류',m['hold'],'CER',format(m['cer'],'.2%'))
    print('원본·라벨·키는 공유하지 마세요. 집계 공개도 승인 범위를 확인하세요.')

if __name__=='__main__':
    try:
        main()
    except Stop as e:
        sys.exit('확인 필요 · '+str(e))
    except ImportError as e:
        sys.exit('검사 환경에 패키지가 없습니다. '+str(e.name)+' · 설치 안내를 확인하세요.')
    except (zipfile.BadZipFile,EOFError):
        sys.exit('ZIP 손상 또는 다운로드 미완료입니다. 분할 파일이라면 공식 안내에 따라 먼저 병합하세요.')
    except Exception as e:
        sys.exit('검사 미완료 · 오류 종류 '+type(e).__name__+' · 원문과 경로는 출력하지 않습니다.')
