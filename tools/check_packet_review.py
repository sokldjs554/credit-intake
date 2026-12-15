"""Stage 18. Use stored field decisions and simulated immutable packet revisions."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import zipfile

TYPES = ('application','business_registration','financial_statement','tax_certificate','account_statement')


def make_documents(mixed=False):
    kinds = [TYPES[0], *([TYPES[0]] if mixed else []), *TYPES[1:]]
    lengths = [3, *([2] if mixed else []), 1,4,1,4]
    docs = []
    page = 1
    for kind, length in zip(kinds, lengths):
        docs.append(dict(kind=kind, disposition='included', range=dict(first=page,last=page+length-1)))
        page += length
    return docs


def edit(docs, i, **update):
    result = deepcopy(docs)
    result[i].update(update)
    return result


def check_review(user):
    count = 0
    def test(fn, want, *args):
        nonlocal count
        before = deepcopy(args)
        got = user[fn](*args)
        assert args == before, f'{fn} 입력이 변경됐습니다.'
        assert type(got) is type(want) and want == got, f'{fn} 기대 {want!r} 실제 {got!r} 입력 {args!r}'
        count += 1
    normal, mixed = make_documents(), make_documents(True)
    fixed = edit(mixed,1,disposition='quarantined',reason='다른 기업 신청서')
    for docs,n,want in [(normal,13,True),(fixed,15,True),(normal,14,False),(normal,12,False),
                        (normal[::-1],13,False),([],0,False),([],1,False),(normal,13.0,False),
                        (normal[:1],3,True),([dict(range=dict(first=1,last=1))],True,False),
                        ([dict(range=dict(first=1,last=20))],20,True),
                        ([dict(range=dict(first=1,last=21))],21,False)]:
        test('covers_pages',want,docs,n)
    for value in [dict(first=4,last=3),dict(first=3,last=4),dict(first=5,last=5),
                  dict(first=4,last=4.0),dict(first=4),None]:
        test('covers_pages',False,edit(normal,1,range=value),13)
    test('covers_pages',False,edit(normal,0,range=dict(first=True,last=3)),13)
    for docs, want in [(normal,[]),(fixed,[]),(mixed,['duplicate:application']),
                       (edit(fixed,1,reason='  '),['reason']),
                       (edit(fixed,1,reason=None),['reason']),
                       (edit(fixed,1,disposition='removed'),['disposition']),
                       (edit(normal,3,kind='unknown'),['unknown','missing:tax_certificate']),
                       (edit(normal,4,kind=TYPES[2]),['duplicate:financial_statement','missing:account_statement']),
                       (edit(mixed,1,kind=None,disposition='quarantined',reason='타사'),[]),
                       (edit(fixed,0,kind=None),['unknown','missing:application']),
                       ([],['missing:'+kind for kind in TYPES]),
                       (edit(edit(edit(fixed,1,reason=''),0,disposition='bad'),3,kind='unknown'),
                        ['disposition','reason','unknown','missing:application','missing:financial_statement'])]:
        test('document_issues',want,docs)
    good = dict(packet_id='Q',revision=1,issues=[])
    for check, why in [(good,[]),(None,['stale']),({},['stale']),
                       (dict(good,revision=True),['stale']),(dict(good,revision=1.0),['stale']),
                       (dict(good,revision=2,issues=['tax']),['stale']),
                       (dict(good,packet_id='X'),['stale']),
                       (dict(packet_id='Q',revision=1),['invalid_checks']),
                       (dict(good,issues=''),['invalid_checks']),
                       (dict(good,issues=['tax',' ']),['invalid_checks']),
                       (dict(good,issues=[None]),['invalid_checks']),
                       (dict(good,issues=['tax','account','tax']),['field:tax','field:account'])]:
        test('review',('needs_review' if why else 'ready',why),normal,13,'Q',1,check)
    test('review',('needs_review',['coverage','duplicate:application','stale']),mixed,13,'Q',2,good)
    return count


def simulate(user, rows):
    normal, mixed = make_documents(), make_documents(True)
    fixed = edit(mixed,1,disposition='quarantined',reason='다른 기업 신청서')
    results = []
    def record(label, docs, n, packet_id, rev, check, expected):
        args = (docs,n,packet_id,rev,check)
        before = deepcopy(args)
        state, issues = user['review'](*args)
        assert args == before and issues == expected and state == ('needs_review' if expected else 'ready'), label
        results.append(dict(case=label,documents=docs,pages=n,packet_id=packet_id,revision=rev,
                            checked=check,state=state,issues=issues))
    for i, row in enumerate(rows,1):
        key = f'F{i:02}'
        check = dict(packet_id=key,revision=1,issues=row['issues'])
        record(row['case'],normal,13,key,1,check,['field:'+x for x in row['issues']])
    # This fixture controls the downstream result. No approval or external system is contacted.
    current = dict(packet_id='M',revision=1,issues=[])
    record('신청서 중복',mixed,15,'M',1,current,['duplicate:application'])
    record('격리 후 이전 결과',fixed,15,'M',2,current,['stale'])
    record('격리 후 새 검사',fixed,15,'M',2,dict(current,revision=2),[])
    return results


def run_review(root, raw, digest):
    from IPython.display import display, FileLink
    assert sha256(raw.encode()).hexdigest() == digest
    path = root/'review_stage18.py'
    if not path.is_file():
        raise FileNotFoundError('1번과 2번을 먼저 실행하세요.')
    code = path.read_bytes()
    if any(s.strip().startswith(b'raise NotImplementedError') for s in code.splitlines()):
        print('2번의 세 곳을 작성하고 2번과 3번을 다시 실행하세요. ZIP을 만들지 않았습니다.')
        return
    user = runpy.run_path(str(path))
    tests = check_review(user)
    rows = simulate(user,json.loads(raw)['rows'])
    h = sha256(code).hexdigest()
    report = dict(stage='packet-review-v1',synthetic=True,source_sha256=h,
                  stage17_sha256=digest,tests=tests,rows=rows)
    dest = root/f'packet-review-local-{h[:8]}.zip'
    tmp = dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('rules/packet_review.py',code)
        z.writestr('validation.json',json.dumps(report,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('rules/packet_review.py')==code
    tmp.replace(dest)
    for r in rows:
        print(r['case'],r['state'],', '.join(r['issues']))
    print('검사',tests,'건 · 검수 상태',len(rows),'건 완료',dest)
    display(FileLink(dest.name))
