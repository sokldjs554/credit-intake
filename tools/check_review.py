"""Offline replay of the recorded stage-05 predictions at a fixed review budget."""
import json
from pathlib import Path
from hashlib import sha256
import platform
import zipfile
import runpy
from collections import Counter


def verify_review(user):
    split,select,score=[user[k] for k in ['split_ranges','select_review','score']]
    def rejects(fn,*args):
        try:
            fn(*args)
        except ValueError:
            return True
        return False
    def counts(a,b,c,d):
        return dict(missed_same=a,missed_cross=b,false_splits=c,exact_packets=d)
    starts=[6,2]
    pool=[('Z',j,1.) for j in range(2,19)]+[('B',2,0.01),('A',10,-.01),('A',3,.01)]
    before=pool.copy()
    rows=[('B',2,'continue',0),('A',2,'same_type',0),('C',2,'cross_type',0),
          ('A',3,'continue',1),('B',3,'same_type',1),('D',2,'continue',0)]
    checks=[
        ('쪽 범위와 입력 보존',lambda:split(8,starts)==[(1,1),(2,5),(6,8)] and starts==[6,2]),
        ('한 쪽 및 연속 경계',lambda:split(1,[])==[(1,1)] and split(3,[2,3])==[(1,1),(2,2),(3,3)]),
        ('잘못된 쪽 번호',lambda:all(rejects(split,n,s) for n,s in [(0,[]),(True,[]),(2.0,[]),(2,[1]),(3,[2,2]),(3,[4]),(3,[2.0])])),
        ('검토량과 동점 순서',lambda:select(pool)==[('A',3),('A',10)] and pool==before),
        ('절댓값 순서와 내림',lambda:select(pool[:8]+[('X',5,-2.),('D',3,-.03),('E',3,.08)])==[('D',3)]),
        ('검토량 0',lambda:select([])==[] and select(pool[:9])==[]),
        ('유효하지 않은 점수',lambda:all(rejects(select,[('A',2,x)]) for x in [float('inf'),float('-inf'),float('nan')])),
        ('검토 후보 중복',lambda:rejects(select,[('X',4,.1),('X',4,-.1)])),
        ('세 오류와 전체 일치',lambda:score(rows)==counts(1,1,1,2)),
        ('빈 평가와 전부 정답',lambda:score([])==counts(0,0,0,0) and score([('A',2,'cross_type',1),('A',3,'continue',0)])==counts(0,0,0,1)),
    ]
    good,bad=[],[]
    for label,test in checks:
        try:
            if test(): good.append(label)
            else: bad.append(label)
        except Exception as exc:
            bad.append(f"{label} · {type(exc).__name__} {str(exc)[:80]}")
    print(f"검사 {len(good)}/10 통과")
    if bad:
        raise AssertionError('셀 2를 수정하고 2, 3을 다시 실행하세요.\n'+'\n'.join(bad))
    return good


def replay_review(user,rows,scores,baseline):
    assert len(scores)==len(rows)==65
    blind=[(r['packet'],r['page'],z) for r,z in zip(rows,scores)]
    chosen=user['select_review'](blind.copy())
    assert len(chosen)==len(set(chosen))==6
    assert chosen==[(p,i) for p,i,z in sorted(blind,key=lambda t:(abs(t[2]),t[0],t[1]))[:6]]
    outcome={'selected':chosen}
    for corrected in (False, True):
        label='review_simulation' if corrected else 'before'
        scored=[]
        starts={p:[] for p,i,z in blind}
        pages=Counter()
        for r,(p,i,z) in zip(rows,blind):
            pred=r['target'] if corrected and (p,i) in chosen else int(z>=0)
            scored.append((p,i,r['relation'],pred))
            pages[p]+=1
            if pred: starts[p].append(i)
        metrics=user['score'](scored)
        if not corrected and metrics!=baseline:
            raise AssertionError("5단계 기록과 재계산한 오류 수가 다릅니다.")
        ranges={p:user['split_ranges'](pages[p]+1,s) for p,s in starts.items()}
        for p,spans in ranges.items():
            assert [n for a,b in spans for n in range(a,b+1)]==list(range(1,pages[p]+2))
            assert [a for a,b in spans[1:]]==starts[p]
        truth={p:[] for p in starts}
        for r in rows:
            if r['target']:truth[r['packet']].append(r['page'])
        assert metrics['exact_packets']==sum(starts[p]==truth[p] for p in starts)
        outcome[label]=dict(metrics=metrics,ranges=ranges)
    return outcome


def run_review(root,rows,models,submission_digest):
    from IPython.display import FileLink, display
    src=root/'review_stage06.py'
    if not src.is_file():
        raise FileNotFoundError("1번과 2번 셀을 실행하세요.")
    code=src.read_bytes()
    if any(line.lstrip().startswith(b"raise NotImplementedError") for line in code.splitlines()):
        print("셀 2의 세 함수를 작성하고 셀 2와 3을 차례로 실행하세요.")
        return
    user=runpy.run_path(str(src))
    tests=verify_review(user)
    result={}
    print("5단계에 저장된 개발용 로짓 재채점 · 검토 시 정답을 안다고 가정")
    for name,run in models.items():
        result[name]=replay_review(user,rows,run['development_logits'],run['diagnostics'])
        print(name,'검토 대상',result[name]['selected'])
        for label in ['before','review_simulation']:
            print(label,result[name][label]['metrics'])
        print('P02 검토 전 분할',result[name]['before']['ranges']['P02'])
    print('P02 정답 구간',user['split_ranges'](15,[4,6,7,11,12]))
    repeated=Counter((r['left'],r['right']) for r in rows if r['target']==0 and r['logit']>=0)
    print("두 쪽 모델 과분할",sum(repeated.values()),"회 · 고유 쌍",len(repeated),"개")
    digest=sha256(code).hexdigest()
    record=dict(stage="review-v1",source_sha256=digest,submission_sha256=submission_digest,
                tests=tests,python=platform.python_version(),synthetic=True,review_is_oracle=True,
                threshold_logit=0,development_replay=result)
    dest=root/f"review-local-{digest[:8]}.zip"
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr("evaluation/review.py",code)
        z.writestr("validation.json",json.dumps(record,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read("evaluation/review.py")==code
    tmp.replace(dest)
    print("이번 실행에서 나온 파일",dest)
    display(FileLink(dest.name))
