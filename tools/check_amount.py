"""Offline KIE exercise. Student functions see OCR only and an inclusive page range."""
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
import json, runpy, zipfile

def check_user(user):
    parse,select,status=[user[k] for k in ['parse_won','select_amount','field_status']]
    def row(i,page,text,label='신청 금액'):
        return dict(id=i,page=page,label=label,value=text,label_box=[1,1,2,2],value_box=[3,1,4,2])
    probes=[(parse,[s],v) for s,v in [(' 0 원 ',0),('1,234,000원',1234000),('81 천원',81000),
          (' 2 백만원',2000000),('2321원',2321),('1,0 원',None),('1 2원',None),('3',None),
          ('-1원',None),('１원',None),('2.1천원',None),('12원 합계',None),(None,None)]]
    good=row('a',2,'8천원')
    same=row('b',3,'8,000원')
    other=row('c',2,'2 원')
    mix=[row('x',1,'32 원'),good,row('k',2,'45 원','기존 신청금액'),same,row('z',4,'1원')]
    probes += [(select,[mix,[2,3]],(8000,['a','b'],'matched')),
        (select,[[row('t',2,'1원',None)],[1,2]],(None,[],'missing')),
        (select,[[other,good,same],[2,3]],(None,['c','a','b'],'conflict')),
        (select,[[good,row('d',2,'')],[2,2]],(None,['a','d'],'unreadable')),
        (select,[[row('e',3,'0원')],[3,3]],(0,['e'],'matched'))]
    probes.extend((status,[a,r],s) for a,r,s in [
        (None,'missing','review'),(1,'conflict','review'),(None,'matched','review'),
        (0,'matched','nonpositive'),(-1,'matched','nonpositive'),(300,'matched','ready')])
    for i,(fn,args,want) in enumerate(probes,1):
        args_copy=deepcopy(args)
        got=fn(*args)
        if got!=want or args_copy!=args or (fn==parse and want is not None and type(got)!=int):
            raise AssertionError(f'{i}번 {fn.__name__} · 기대 {want!r} · 실제 {got!r} · 입력 변경도 확인하세요.')
    print('구현 검사',len(probes),'건 통과')
    return len(probes)

def evaluate(user,cases):
    rows=[]
    counts=dict(correct=0,wrong=0,missed=0,safe_hold=0,unsafe_fill=0)
    for item in cases:
        raw=item['rows']
        span=item['span']
        target=item['expected']
        amount,ids,why=user['select_amount'](deepcopy(raw),span.copy())
        status=user['field_status'](amount,why)
        sources=[r for r in raw if span[0]<=r['page']<=span[1] and ''.join(r['label'].split())=='신청금액']
        if ids!=[r['id'] for r in sources]:
            raise AssertionError(item['key']+' · 원문 후보와 구간을 확인하세요.')
        if amount is not None and (type(amount)!=int or not sources or why!='matched'):
            raise AssertionError(item['key']+' · 금액이나 근거가 잘못됐습니다.')
        if target is None:
            flag='safe_hold' if amount is None else 'unsafe_fill'
        else:
            flag='missed' if amount is None else 'correct' if amount==target else 'wrong'
        counts[flag]+=1
        rows.append(dict(key=item['key'],expected=target,amount=amount,reason=why,status=status,
                         evidence=sources,outcome=flag))
        print(item['key'],amount,why,status,ids)
    print('정답',counts['correct'],'오기입',counts['wrong'],'누락',counts['missed'],
          '안전 보류',counts['safe_hold'],'근거 부족 기입',counts['unsafe_fill'])
    return dict(rows=rows,counts=counts)

def run_amount(root,record,source_hash):
    from IPython.display import display,FileLink
    path=root/'amount_stage14.py'
    if not path.exists():
        raise FileNotFoundError('먼저 1번과 2번 셀을 실행하세요.')
    code=path.read_bytes()
    if any(x.lstrip().startswith(b'raise NotImplementedError') for x in code.splitlines()):
        print('2번 세 곳을 작성하고 2번과 3번 셀을 다시 실행하세요. 이번에는 ZIP을 만들지 않았습니다.')
        return
    user=runpy.run_path(str(path))
    count=check_user(user)
    report=evaluate(user,record['cases'])
    digest=sha256(code).hexdigest()
    report.update(source_sha256=digest,stage='amount-v1',synthetic=True,tests=count,ocr_sha256=source_hash)
    dest=root/f'amount-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('extract/application_amount.py',code)
        z.writestr('validation.json',json.dumps(report,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('extract/application_amount.py')==code
    tmp.replace(dest)
    print('검사 및 추출 완료',dest)
    display(FileLink(dest.name))
