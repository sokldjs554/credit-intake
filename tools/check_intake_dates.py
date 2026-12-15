"""Offline stage 17 contract checks and five-document scenarios."""
import json
import runpy
import zipfile
from datetime import date, datetime, timezone, timedelta
from hashlib import sha256
from pathlib import Path

STAMP = datetime(2026, 12, 14, 15, tzinfo=timezone.utc)
BASE = dict(applied='2026-12-15', closed='2025.12.31', issued='2026-12-01',
            expires='2026-12-15', start='2026-11-01', end='2026-12-15')


def check_dates(user):
    n = 0
    def verify(name, want, *args):
        nonlocal n
        before = repr(args)
        got = user[name](*args)
        assert before == repr(args), f'{name} 입력을 바꿨습니다.'
        assert type(got) is type(want) and got == want, f'{name} {args} 기대 {want!r} 실제 {got!r}'
        n += 1

    verify('parse_day', date(2024, 2, 29), ' 2024.02.29 ')
    verify('parse_day', date(2025, 2, 28), '2025-02-28')
    for x in [None, 20261215, '', '2025-02-29', '2026.02-05', '2026-9-06',
              '２０２６-01-02', '20260101', '2024-12-31T00:00', '2026-13-01']:
        verify('parse_day', None, x)
    for x in [None, '2026-12-14', STAMP.replace(tzinfo=None), STAMP.date()]:
        verify('seoul_day', None, x)
    verify('seoul_day', date(2026,12,15), STAMP)
    verify('seoul_day', date(2026,12,14), STAMP-timedelta(seconds=1))
    verify('seoul_day', date(2026,12,15), STAMP.astimezone(timezone(timedelta(hours=-7))))
    verify('seoul_day', date(2026,12,31), datetime.fromisoformat('2027-01-01T00:10:00+11:00'))
    verify('date_issues', ['received_at'], {}, None)
    verify('date_issues', [], dict.fromkeys(BASE, '2026.12.15'), STAMP)
    verify('date_issues', ['application','financial','tax','account'], {}, STAMP)
    for key, code in zip(BASE, ['application','financial','tax','tax','account','account']):
        verify('date_issues', [code], {k:v for k,v in BASE.items() if k!=key}, STAMP)
    for update, codes in [
        (dict(applied='2026-12-16',closed='2027-01-01'), ['application','financial']),
        (dict(issued='2026-12-16'), ['tax']), (dict(expires='2026-12-14'), ['tax']),
        (dict(start='2026-12-16'), ['account']), (dict(end='2026-12-16'), ['account']),
        (dict(closed='2026-02-29', issued=None, expires='', start=''), ['financial','tax','account']),
    ]:
        verify('date_issues', codes, {**BASE,**update}, STAMP)
    return n


def packets(user, company, amount, pairs):
    results = []
    # 기업 식별 값과 OCR은 P01, P04에서 가져옵니다. 나머지는 고정한 합성 입력입니다.
    cases = [
        ('만료 당일', {}, []),
        ('만료 전날까지 유효', dict(expires='2026-12-14'), ['tax']),
        ('결산일 오류', dict(closed='2026-02-29'), ['financial']),
        ('신청일 미래와 거래기간 역전', dict(applied='2026-12-16',start='2027-01-01'), ['application','account']),
        ('등록증 기업번호 불일치', dict(pair='P04'), ['company']),
        ('매출 단위 누락', dict(sales='320'), ['sales']),
        ('다른 기업 재무제표', dict(fin_id='900111'), ['financial_id']),
        ('예금주 다름', dict(holder='가상 하늘'), ['holder']),
        ('거래내역 기업번호 누락', dict(bank_id=None), ['account_id']),
        ('신청금액 0원과 만료일 누락', dict(request='0원',expires=None), ['request','tax']),
        ('발급 당일과 매출 0원', dict(issued='2026.12.15',sales='0 원'), []),
    ]
    for label, changes, expected in cases:
        p = pairs[changes.get('pair','P01')]
        args = (p['rows'],p['application'],p['registration'],p['revision'])
        match, states = company['compare'](*args)
        def app(field):
            return company['extract_field'](p['rows'],p['application'],p['revision'],field)[0]
        num = app('기업번호')
        f = dict(**BASE, fin_id=num, bank_id=num, holder=app('상호'),
                 request='32,000 천원', sales='45 백만원')
        f.update(changes)
        request, _, reason = amount['select_amount'](
            [dict(id='mock',page=1,label='신청금액',value=f['request'])],p['application'])
        sales = amount['parse_won'](f['sales'])
        norm = company['normalize']
        checks = dict(company=match, request=amount['field_status'](request,reason)=='ready',
                      financial_id=num is not None and norm('기업번호',f['fin_id'])==num,
                      sales=sales is not None, account_id=num is not None and norm('기업번호',f['bank_id'])==num,
                      holder=app('상호') is not None and norm('상호',f['holder'])==app('상호'))
        failures = [k for k,v in checks.items() if not v]
        failures.extend(user['date_issues']({k:f[k] for k in BASE},STAMP))
        assert failures == expected, f'{label} 기대 {expected} 실제 {failures}'
        results.append(dict(case=label,pair=p['key'],inputs=f,company=states,request=request,
                            sales=sales,issues=failures))
    return results


def run_dates(root, sources, hashes, pairs):
    from IPython.display import display, FileLink
    src = root/'dates_stage17.py'
    if not src.is_file():
        raise FileNotFoundError('1번과 2번을 먼저 실행하세요.')
    code = src.read_bytes()
    if any(s.strip().startswith(b'raise NotImplementedError') for s in code.splitlines()):
        print('2번의 세 곳을 작성한 뒤 2번과 3번을 다시 실행하세요. ZIP을 만들지 않았습니다.')
        return
    modules = {}
    for k, source in sources.items():
        assert sha256(source.encode()).hexdigest() == hashes[k]
        modules[k] = {}
        exec(compile(source, k+'.py', 'exec'), modules[k])
    user = runpy.run_path(str(src))
    n = check_dates(user)
    rows = packets(user,modules['company'],modules['amount'],pairs)
    digest = sha256(code).hexdigest()
    report = dict(stage='intake-dates-v1',synthetic=True,source_sha256=digest,
                  dependencies=hashes,tests=n,received_at=STAMP.isoformat(),
                  seoul_day=user['seoul_day'](STAMP).isoformat(),rows=rows)
    dest = root/f'dates-local-{digest[:8]}.zip'
    tmp = dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('rules/intake_dates.py',code)
        z.writestr('validation.json',json.dumps(report,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('rules/intake_dates.py')==code
    tmp.replace(dest)
    print('서울 최초 접수일',report['seoul_day'])
    for r in rows:
        print(r['case'],'·',', '.join(r['issues']) or '규칙 충족')
    print('날짜 검사',n,'건과 접수 시나리오',len(rows),'건 완료',dest)
    display(FileLink(dest.name))
