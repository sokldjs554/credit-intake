"""Independent paired audit of the locked test scores."""
from pathlib import Path
from hashlib import sha256
from statistics import mean
import json,runpy,zipfile,platform


def check(user):
    exact,change,gate=[user[k] for k in ('packet_exact','paired_change','passes_gate')]
    def rejects(fn,*args):
        try:fn(*args)
        except ValueError:return True
        return False
    def metric(s=1,f=2,e=3):
        return dict(missed_same=s,false_splits=f,exact_packets=e)
    rows=[('A',3,1,0),('B',2,1,1),('A',2,0,0),('C',2,0,None)]
    cases=[
        ('빈 입력',lambda:exact([])=={}),
        ('오류와 보류 유지',lambda:exact(rows)=={'A':False,'B':True,'C':False}),
        ('중복 위치 거부',lambda:rejects(exact,rows+rows[:1])),
        ('다른 묶음 거부',lambda:rejects(change,{'a':True},{'b':True})),
        ('같은 ID 대조',lambda:change({'a':True,'b':False,'c':False,'d':True,'e':False},
            {'b':True,'d':True,'e':False,'a':False,'c':True})==dict(gained=2,lost=1,both=1,neither=1)),
        ('동종 누락 감소',lambda:gate(metric(),metric(.99)) is True),
        ('동종 누락 동률',lambda:gate(metric(),metric(1,0,4)) is False),
        ('과분할 증가',lambda:gate(metric(),metric(0,2.01,4)) is False),
        ('완전 일치 감소',lambda:gate(metric(),metric(0,1,2.9)) is False),
        ('개선 조건 충족',lambda:gate(metric(),metric(0,1,4)) is True)]
    passed,failures=[],[]
    for label,fn in cases:
        try:
            if fn():passed.append(label)
            else:failures.append(label)
        except Exception as exc:failures.append(label+' · '+str(exc)[:90])
    print(f'검사 {len(passed)}/10 통과')
    if failures:raise AssertionError('2번을 수정한 뒤 2와 3을 다시 실행하세요.\n'+'\n'.join(failures))
    return passed


def audit(data,user):
    output={}
    for condition,entry in data['conditions'].items():
        rows=entry['rows']
        assert len(rows)==132
        rule=user['packet_exact']([(p,i,y,v) for (p,i,a,b,y,k),v in zip(rows,entry['rule']['predictions'])])
        assert sum(rule.values())==entry['rule']['metrics']['exact_packets']
        summary={}
        stats={}
        for seed,models in entry['runs'].items():
            summary[seed]={}
            for stage in ('before','review_simulation'):
                outcomes={}
                for name,run in models.items():
                    predictions=[]
                    selected=sorted(range(132),key=lambda i:(abs(run['logits'][i]),rows[i][0],rows[i][1]))[:13]
                    assert [rows[i][:2] for i in selected]==run['selected']
                    for j,(p,i,a,b,y,k) in enumerate(rows):
                        v=y if stage!='before' and j in selected else int(run['logits'][j]>=0)
                        predictions.append((p,i,y,v))
                    outcomes[name]=user['packet_exact'](predictions)
                    assert len(outcomes[name])==12
                    got=dict(exact_packets=sum(outcomes[name].values()),
                             missed_same=sum(r[5]=='same_type' and v==0 for r,(*_,v) in zip(rows,predictions)),
                             false_splits=sum(y==0 and v==1 for p,i,y,v in predictions),
                             missed_cross=sum(r[5]=='cross_type' and v==0 for r,(*_,v) in zip(rows,predictions)))
                    assert all(value==run[stage][k] for k,value in got.items())
                    stats.setdefault((name,stage),[]).append(got)
                summary[seed][stage]=user['paired_change'](outcomes['pair'],outcomes['hybrid'])
                assert sum(summary[seed][stage].values())==12
        def average(mode,stage):
            values=stats[mode,stage]
            return {key:mean(v[key] for v in values) for key in values[0]}
        after='review_simulation'
        pair=average('pair',after)
        hybrid=average('hybrid',after)
        passed=user['passes_gate'](pair,hybrid)
        assert passed==entry['passed']
        output[condition]=dict(by_seed=summary,passed=passed,reviewed_pair=pair,reviewed_hybrid=hybrid)
        print(condition,'· 묶음 전체 일치 / 12 · 검토 전',*[average(m,'before')['exact_packets'] for m in ('pair','hybrid')],
              '· 모의 검토 후',pair['exact_packets'],hybrid['exact_packets'],'· 채택 조건',passed)
    return output


def run_audit(root,raw,expected):
    from IPython.display import FileLink, display
    if sha256(raw).hexdigest()!=expected:raise ValueError('저장 결과의 해시가 다릅니다.')
    src=root/'audit_stage08.py'
    if not src.exists():raise FileNotFoundError('1번과 2번 셀을 실행하세요.')
    code=src.read_bytes()
    if any(line.lstrip().startswith(b'raise NotImplementedError') for line in code.splitlines()):
        print('셀 2의 세 함수를 작성하고 셀 2와 3을 다시 실행하세요.')
        return
    user=runpy.run_path(str(src))
    tests=check(user)
    print('지표 순서는 이미지 두 쪽, OCR 결합입니다.')
    result=audit(json.loads(raw),user)
    digest=sha256(code).hexdigest()
    record=dict(stage='audit-v1',tests=tests,python=platform.python_version(),source_sha256=digest,
                result_sha256=expected,synthetic=True,cached_predictions=True,audit=result)
    dest=root/f'audit-local-{digest[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('evaluation/audit.py',code)
        z.writestr('validation.json',json.dumps(record,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(tmp) as z:assert z.testzip() is None and z.read('evaluation/audit.py')==code
    tmp.replace(dest)
    print('이번 실행에서 나온 파일',dest)
    display(FileLink(dest.name))
