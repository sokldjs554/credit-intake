"""Replay submitted code, exercise a cross-product of rule inputs and stale writes."""
import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from rules import packet_review as user
from serving.review_store import ReviewStore, RevisionConflict
from tools.check_packet_review import check_review, simulate, make_documents, edit
from tools.recheck_dates import replay as replay_dates

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT/'records/18'


def replay():
    previous = replay_dates()
    report = json.loads((DIR/'submission.json').read_text())
    actual = dict(stage='packet-review-v1', synthetic=True,
                  source_sha256=sha256(Path(user.__file__).read_bytes()).hexdigest(),
                  stage17_sha256=sha256((DIR.parent/'17/submission.json').read_bytes()).hexdigest(),
                  tests=check_review(vars(user)), rows=simulate(vars(user),previous['rows']))
    assert actual == report
    return actual


def extra():
    # Explicit expectations independent of the implementation. Each row spans 15 pages.
    base = make_documents(True)
    fixed = edit(base,1,disposition='quarantined',reason='다른 기업')
    good = dict(packet_id='S',revision=7,issues=[])
    scenarios = [
        ('격리 완료', fixed, []),
        ('신청서 중복', base, ['duplicate:application']),
        ('쪽 누락', edit(fixed,1,range=dict(first=5,last=5)), ['coverage']),
        ('쪽 중복', edit(fixed,1,range=dict(first=3,last=5)), ['coverage']),
        ('사유 공백', edit(fixed,1,reason='\t'), ['reason']),
        ('미지원 서류', edit(fixed,3,kind='unknown'), ['unknown','missing:financial_statement']),
        ('납세증명서 중복', edit(fixed,5,kind='tax_certificate'),
         ['duplicate:tax_certificate','missing:account_statement']),
        ('격리 해제 오류', edit(fixed,1,disposition='discard'), ['disposition']),
        ('정상 순서 변경', [dict(d,kind=k) for d,k in zip(fixed,
            ['account_statement','unknown','application','tax_certificate',
             'financial_statement','business_registration'])], []),
    ]
    checks = [
        ('현재', good, []), ('이전', dict(good,revision=6), ['stale']),
        ('미래', dict(good,revision=8), ['stale']), ('타 접수', dict(good,packet_id='T'), ['stale']),
        ('미실행', None, ['stale']), ('잘못된 자료형', dict(good,revision=7.0), ['stale']),
        ('빈 코드', dict(good,issues=[' ']), ['invalid_checks']),
        ('중복 코드', dict(good,issues=['tax','account','tax']), ['field:tax','field:account']),
    ]
    rows = []
    for label, docs, reasons in scenarios:
        for name, check, errors in checks:
            args = (docs,15,'S',7,check)
            before = deepcopy(args)
            state, issues = user.review(*args)
            assert before == args
            expected = reasons+errors
            rows.append(dict(case=label,check=name,expected=expected,issues=issues,
                             expected_state='needs_review' if expected else 'ready',state=state))
    return dict(cases=rows,
                false_pass=sum(r['state']=='ready' and bool(r['expected']) for r in rows),
                false_hold=sum(r['state']!='ready' and not r['expected'] for r in rows),
                exact=sum(r['issues']==r['expected'] and r['state']==r['expected_state'] for r in rows))


def transitions(path):
    # Verified P01 field scenarios are used as fixtures, not derived from the PDF.
    fields = replay_dates()['rows']
    db, worker = ReviewStore(path), ReviewStore(path)
    history = []
    def capture(label, expected, blocked=False):
        snap = db.snapshot('M')
        assert snap['issues'] == expected
        assert snap['state'] == ('needs_review' if expected else 'ready')
        history.append(dict(label=label,blocked=blocked,**snap))

    def finish(snap):
        idx = snap['body']['fixture']
        worker.complete(dict(packet_id=snap['packet_id'],revision=snap['revision'],
                             issues=fields[idx]['issues']))

    def rejected(fn):
        try:
            fn()
        except RevisionConflict:
            return
        raise AssertionError('stale write accepted')

    body = dict(pages=15, documents=make_documents(True), fixture=0)
    try:
        db.create('M',body)
        original = db.snapshot('M')
        finish(original)
        capture('두 기업의 신청서가 섞임',['duplicate:application'])
        body['documents'] = edit(body['documents'],1,disposition='quarantined',reason='다른 기업 신청서')
        db.replace('M',1,body)
        capture('4~5쪽 격리 후 재검사 대기',['stale'])
        rejected(lambda: finish(original))
        capture('이전 버전 검사 결과 도착',['stale'],True)
        current = db.snapshot('M')
        finish(current)
        capture('격리 후 현재 버전 검사 완료',[])
        body['fixture'] = 1
        db.replace('M',2,body)
        capture('증명서 만료일 변경',['stale'])
        rejected(lambda: worker.replace('M',2,current['body']))
        capture('이전 화면에서 수정 시도',['stale'],True)
        finish(db.snapshot('M'))
        capture('변경한 날짜로 재검사',['field:tax'])
        rejected(lambda: finish(current))
        capture('이전 정상 결과로 덮어쓰기 시도',['field:tax'],True)
    finally:
        worker.close()
        db.close()
    reopened = ReviewStore(path)
    try:
        assert reopened.snapshot('M')['issues']==['field:tax']
    finally:
        reopened.close()
    return history


def evaluate():
    report = replay()
    challenge = extra()
    with TemporaryDirectory() as tmp:
        history = transitions(Path(tmp)/'state.db')
    return dict(synthetic=True, tests=report['tests'], scenarios=len(report['rows']),
                ready=sum(r['state']=='ready' for r in report['rows']), extra=challenge,
                history=history, rejected=sum(r['blocked'] for r in history), reopen_verified=True)


if __name__=='__main__':
    result = evaluate()
    out = DIR/'recheck.json'
    text = json.dumps(result,indent=2,ensure_ascii=False)+'\n'
    if out.exists() and out.read_text()!=text:
        raise ValueError('different replay')
    out.write_text(text)
    print({k:v for k,v in result.items() if k not in ('extra','history')})
    print({k:v for k,v in result['extra'].items() if k!='cases'})
