"""Versioned synthetic application / business-registration checks."""
import json,zipfile,runpy
from hashlib import sha256
from pathlib import Path
from copy import deepcopy

NAMES=('기업번호','상호','대표자')

def check_user(user):
    norm,extract,compare=(user[k] for k in ('normalize','extract_field','compare'))
    def row(i,p,label,value,rev=2):
        return dict(id=str(i),revision=rev,page=p,label=label,value=value)
    tests=[(norm,[field,t],v) for field,t,v in [
        ('기업번호',' 007-123 ','007123'),('기업번호','008019','008019'),('기업번호','00-7019',None),
        ('기업번호','００７123',None),('기업번호','123 456',None),('상호',' (주) 모 의 ','(주)모의'),
        ('대표자','  ',None),('상호',None,None),('기타','123',None)]]
    a=[row(1,3,'상 호','모 의'),row(2,4,'상호','모의'),row(3,3,'상호','구버전',1),
       row(4,2,'상호','다른 회사'),row(5,3,'이전 상호','별도'),row(6,4,None,'모의')]
    tests.extend([(extract,[a,[3,4],2,'상호'],('모의',['1','2'],'ok')),
                  (extract,[a,[3,4],3,'상호'],(None,[],'missing')),
                  (extract,[a+[row(7,4,'상호','타사')],[3,4],2,'상호'],(None,['1','2','7'],'conflict')),
                  (extract,[a+[row(7,4,'상호','')],[3,4],2,'상호'],(None,['1','2','7'],'invalid'))])
    vals=['031-777','파도','가상 대표']
    rows=[row(str(p)+f,p,f,v) for p in [1,4] for f,v in zip(NAMES,vals)]
    tests.append((compare,[rows,[4,5],[1,2],2],(True,dict.fromkeys(NAMES,'match'))))
    for k in range(3):
        changed=deepcopy(rows)
        changed[k]['value']=['032777','산업','모의 대표'][k]
        wanted=dict.fromkeys(NAMES,'match')
        wanted[NAMES[k]]='mismatch'
        tests.append((compare,[changed,[1,1],[4,4],2],(False,wanted)))
    tests.append((compare,[rows[:-1],[1,1],[4,4],2],(False,dict(zip(NAMES,['match','match','review'])))))
    for i,(fn,args,want) in enumerate(tests,1):
        before=deepcopy(args)
        got=fn(*args)
        if got!=want or before!=args:
            raise AssertionError(f'{i}번 {fn.__name__} · 기대 {want!r} · 실제 {got!r} · 입력도 보존하세요.')
    bad=[([1,3],[3,5]),([0,1],[2,2]),([5,4],[1,1]),([1,1],[4,2]),([3,5],[1,4])]
    for left,right in bad:
        try:compare(rows,left,right,2)
        except ValueError:continue
        raise AssertionError(f'{left} {right} 구간은 ValueError여야 합니다.')
    print('구현 검사',len(tests)+len(bad),'건 통과')
    return len(tests)+len(bad)

def evaluate(user,data):
    results=[]
    counts=dict(valid_match=0,unsafe_match=0,unnecessary_hold=0,correct_hold=0)
    for case in data['cases']:
        rows=case['rows']
        rev=case['revision']
        before=deepcopy(case)
        passed,checks=user['compare'](rows,case['application'],case['registration'],rev)
        evidence={}
        for side in ['application','registration']:
            span=case[side]
            evidence[side]={}
            for field in NAMES:
                value,ids,reason=user['extract_field'](rows,span,rev,field)
                refs=[r for r in rows if span[0]<=r['page']<=span[1] and r['revision']==rev
                      and ''.join(r['label'].split())==field]
                if ids!=[r['id'] for r in refs]:raise AssertionError('원문 근거 오류 '+case['key']+field)
                evidence[side][field]=dict(value=value,reason=reason,refs=refs)
        if before!=case:raise AssertionError('원본 변경')
        for field in NAMES:
            left,right=(evidence[s][field] for s in ['application','registration'])
            state='review' if left['reason']!='ok' or right['reason']!='ok' else (
                  'match' if left['value']==right['value'] else 'mismatch')
            if checks[field]!=state:raise AssertionError('상태와 근거가 일치하지 않습니다.')
        if passed!=all(checks[f]=='match' for f in NAMES):raise AssertionError('최종 대조 결과를 확인하세요.')
        target=case['expected_match']
        outcome=('valid_match' if target else 'unsafe_match') if passed else ('unnecessary_hold' if target else 'correct_hold')
        counts[outcome]+=1
        results.append(dict(key=case['key'],expected=target,passed=passed,checks=checks,outcome=outcome,evidence=evidence))
        print(case['key'],'일치' if passed else '보류',', '.join(f+' '+checks[f] for f in NAMES if checks[f]!='match'))
    print('정상 일치',counts['valid_match'],'잘못 통과',counts['unsafe_match'],'불필요 보류',counts['unnecessary_hold'],'필요 보류',counts['correct_hold'])
    return dict(counts=counts,rows=results)

def run_pair(root,record,h):
    from IPython.display import display,FileLink
    src=root/'company_stage16.py'
    if not src.is_file():raise FileNotFoundError('1번과 2번을 먼저 실행하세요.')
    code=src.read_bytes()
    if any(x.strip().startswith(b'raise NotImplementedError') for x in code.splitlines()):
        print('2번의 세 곳을 작성한 뒤 2번과 3번을 다시 실행하세요. 이번에는 ZIP이 생성되지 않았습니다.')
        return
    user=runpy.run_path(str(src))
    tests=check_user(user)
    result=evaluate(user,record)
    digest=sha256(code).hexdigest()
    result.update(source_sha256=digest,stage='company-pair-v1',synthetic=True,tests=tests,inputs_sha256=h)
    dest=root/f'company-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('extract/company_pair.py',code)
        z.writestr('validation.json',json.dumps(result,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('extract/company_pair.py')==code
    tmp.replace(dest)
    print('검사 및 서류 대조 완료',dest)
    display(FileLink(dest.name))
