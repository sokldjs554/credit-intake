"""Offline stage 13 checker. Never pass the target or document ID into student functions."""
import hashlib, copy, json, runpy, zipfile
from pathlib import Path

def check_user(user):
    norm,vote,review=(user[k] for k in ('normalize_title','title_vote','review'))
    b=['사업자등록증','사 업 자 등 록 증']
    t=['납세증명서']*2
    p=[.05,.85,.05,.03,.02]
    checks=[
        (norm,[' 가\t나 12-3.\n'],'가나12-3.'),(norm,[None],''),
        (vote,[b],(1,'matched')),(vote,[['재무제표','재 무제 표']],(2,'matched')),
        (vote,[['거래내역서']*2],(4,'matched')),(vote,[['기업 여신 신청서']*2],(0,'matched')),
        (vote,[['사 업자등록증 사본']*2],(-1,'unsupported')),
        (vote,[['거래내역서',None]],(-1,'missing')),(vote,[[]],(-1,'missing')),
        (vote,[['납세증명서','재무제표']],(-1,'conflict')),
        (review,[p,b],(1,'confirmed')),(review,[p,t],(-1,'disagree')),
        (review,[[.05,.8,.05,.05,.05],b],(1,'confirmed')),
        (review,[[.05,.15,.05,.65,.1],t],(3,'recovered')),
        (review,[[.1,.4,.4,.05,.05],b],(-1,'tie')),
        (review,[p,['','']],(-1,'missing')),(review,[p,['증명서']*2],(-1,'unsupported')),
        (review,[p,['신청서','사업자등록증']],(-1,'conflict'))]
    for bad in [[1.],[0.]*5,[-.1,.9,.2,0,0],[0,0,0,0,float('nan')],[float('inf')]*5]:
        checks.append((review,[bad,b],(-1,'invalid')))
    for i,(fn,args,expected) in enumerate(checks,1):
        original=copy.deepcopy(args)
        actual=fn(*args)
        if actual!=expected or args!=original:
            raise AssertionError(f'검사 {i} · {fn.__name__}({original!r}) 기대 {expected!r} 실제 {actual!r} · 입력 변경 여부도 확인하세요.')
    print('구현 검사',len(checks),'건 통과')
    return len(checks)

def evaluate(user,rows,mode):
    output=[]
    for row in rows:
        p=row['probability']
        texts=row['readings'] if mode=='recorded' else ['', '']
        vote,why=user['title_vote'](texts.copy())
        pred,reason=user['review'](p.copy(),texts.copy())
        base=row['baseline']
        output.append(dict(key=row['key'],target=row['target'],model=base,title=vote,
                           joint=pred,reason=reason,title_reason=why))
    scores={}
    for method in ('model','title','joint'):
        known=[r for r in output if r['target']>=0]
        unknown=[r for r in output if r['target']<0]
        scores[method]=dict(correct=sum(r[method]==r['target'] for r in known),
            wrong=sum(r[method]>=0 and r[method]!=r['target'] for r in known),
            held=sum(r[method]<0 for r in known),false_accept=sum(r[method]>=0 for r in unknown),
            rejected=sum(r[method]<0 for r in unknown))
    print('제목 원문 사용' if mode=='recorded' else '제목 단서 제거')
    for k,s in scores.items():
        print(k,'정답',s['correct'],'오분류',s['wrong'],'보류',s['held'],'미지원 통과',s['false_accept'],'/ 3')
    return dict(scores=scores,rows=output)

def run_titles(root,fixture):
    from IPython.display import display,FileLink
    src=root/'title_stage13.py'
    if not src.exists():
        raise FileNotFoundError('먼저 1번과 2번 셀을 실행하세요.')
    code=src.read_bytes()
    if any(line.strip().startswith(b'raise NotImplementedError') for line in code.splitlines()):
        print('2번 셀의 세 곳을 작성하고 2번과 3번 셀을 실행하세요. 이번에는 ZIP을 만들지 않았습니다.')
        return
    user=runpy.run_path(str(src))
    tests=check_user(user)
    rows=fixture['rows']
    tests_out={key:evaluate(user,rows,key) for key in ('recorded','removed')}
    for row,out in zip(rows,tests_out['recorded']['rows']):
        print(row['key'],'·',' / '.join(row['readings']),'·',row['baseline'],'→',out['joint'],out['reason'])
    digest=hashlib.sha256(code).hexdigest()
    report=dict(stage='title-v1',source_sha256=digest,synthetic=True,tests=tests,
                inputs=fixture['inputs'],results=tests_out)
    dest=root/f'title-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('models/title_review.py',code)
        z.writestr('validation.json',json.dumps(report,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('models/title_review.py')==code
    tmp.replace(dest)
    print('검사 및 비교 완료',dest)
    display(FileLink(dest.name))
