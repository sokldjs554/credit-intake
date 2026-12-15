"""Local ledger and offline fault injection. No HTTP requests, no real clock delays."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sqlite3
import zipfile


def wire(obj):
    # Fixed synthetic schema only: ASCII keys, no floats, one small integer.
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',',':')).encode()


def freeze(case_id, fields):
    data = dict(case_id=case_id,revision=1,submission_ref='sample-'+case_id,
                entity_ref='fictional-01',company_name=fields['holder'],
                requested_krw=fields['requested_krw'], application_date=fields['applied'],
                fiscal_period_end=fields['closed'], tax_valid_until=fields['expires'],
                statement_end=fields['end'],
                source_document_ids=[f'{case_id}-1-{n}' for n in range(1,6)])
    return dict(data,payload_sha256=sha256(wire(data)).hexdigest())


class LocalLedger:
    """Per-scenario simulated receiver. The receipt survives a dropped response."""
    def __init__(self):
        self.conn = sqlite3.connect(':memory:')
        self.conn.execute("""CREATE TABLE ledger(
          ref TEXT PRIMARY KEY, token TEXT NOT NULL UNIQUE,
          body BLOB NOT NULL, receipt TEXT NOT NULL)""")

    def lookup(self, ref):
        row = self.conn.execute('SELECT receipt FROM ledger WHERE ref=?',(ref,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, token, payload):
        data = dict(payload)
        checksum = data.pop('payload_sha256')
        if sha256(wire(data)).hexdigest()!=checksum:
            return 'rejected', None
        ref = data['submission_ref']
        receipt = dict(case_id=data['case_id'],revision=data['revision'],
                       registration_id='REG-'+ref,payload_sha256=checksum,
                       registered_at='2026-12-15T00:10:00+09:00')
        with self.conn:
            inserted = self.conn.execute('INSERT OR IGNORE INTO ledger VALUES (?,?,?,?)',
                                         (ref, token, wire(data), json.dumps(receipt))).rowcount
            if inserted:
                return 'created', receipt
            old = self.conn.execute('SELECT token,body FROM ledger WHERE ref=?',(ref,)).fetchone()
            if old != (token,wire(data)):
                return 'conflict', None
            return 'reused', self.lookup(ref)


def check_policy(user, p):
    count = 0
    def test(name, want, *args):
        nonlocal count
        old = deepcopy(args)
        got = user[name](*args)
        assert old==args, f'{name} 입력이 변경됐습니다.'
        assert type(got) is type(want) and got==want and (type(want) is bool or type(got[1]) is int), (
            f'{name} 입력 {args!r} 기대 {want!r} 실제 {got!r}')
        count += 1
    ok = dict(packet_id='K',revision=1,state='ready',issues=[])
    test('can_dispatch',True,ok,'K',1)
    test('can_dispatch',True,dict(ok,revision=3),'K',3)
    for r in [None,{},dict(ok,packet_id='Q'),dict(ok,revision=True),dict(ok,revision=1.0),
              dict(ok,revision=2),dict(ok,state='needs_review'),dict(ok,issues=None),
              dict(ok,issues=['stale']),dict(ok,issues=()),{k:v for k,v in ok.items() if k!='issues'}]:
        test('can_dispatch',False,r,'K',1)
    good = dict(case_id=p['case_id'],revision=p['revision'],payload_sha256=p['payload_sha256'],
                registration_id='R-01')
    bad = dict(good,payload_sha256='a'*64)
    test('same_receipt',True,p,good)
    for r in [None,{},bad,dict(good,case_id='different'),dict(good,revision=True),dict(good,revision=1.0),
              dict(good,revision=2),dict(good,registration_id='  '),dict(good,registration_id=10),
              dict(good,payload_sha256=None),dict(good,payload_sha256='A'*64)]:
        test('same_receipt',False,p,r)
    stop = ('needs_reconciliation',0)
    for event in ['created','reused','found']:
        test('decide',('registered',0),event,p,good,4)
        test('decide',stop,event,p,bad,1)
        test('decide',stop,event,p,None,1)
    for event in ['timeout','unavailable']:
        for i in [1,4]:
            test('decide',('lookup',0),event,p,None,i)
    for attempt, delay in enumerate([1,5,25],1):
        test('decide',('retry',delay),'not_found',p,None,attempt)
    test('decide',('exhausted',0),'not_found',p,None,4)
    test('decide',stop,'not_found',p,good,1)
    test('decide',('rejected',0),'rejected',p,None,1)
    for event in ['conflict','lookup_error','unexpected']:
        test('decide',stop,event,p,None,1)
    return count


def exercise(user, review, p, fault):
    allowed = user['can_dispatch'](review,p['case_id'],p['revision'])
    db = LocalLedger()
    log = []
    key = 'demo-'+p['submission_ref']
    original = wire(p)
    try:
        action = 'send' if allowed else 'blocked'
        attempt = 0
        if allowed and fault in ('replay','different'):
            first = deepcopy(p)
            if fault=='different':
                first['requested_krw']='1'
                first.pop('payload_sha256')
                first['payload_sha256']=sha256(wire(first)).hexdigest()
            assert db.put(key,first)[0]=='created'
        while action in ('send','retry','lookup'):
            assert len(log)<10 and original==wire(p), '종료 조건과 본문 변경 여부를 확인하세요.'
            if action=='lookup':
                receipt = db.lookup(p['submission_ref'])
                event = 'found' if receipt else 'not_found'
                if fault=='lookup_error':
                    event,receipt='lookup_error',None
                if fault=='mismatch':
                    receipt = dict(receipt,revision=99)
            else:
                attempt += 1
                if fault=='outage' or (fault in ('temporary','lookup_error') and attempt==1):
                    event,receipt='unavailable',None
                elif fault=='invalid':
                    event,receipt='rejected',None
                else:
                    event,receipt = db.put(key,p)
                    if fault in ('lost','mismatch') and attempt==1:
                        event,receipt='timeout',None
            action,delay = user['decide'](event,p,receipt,attempt)
            log.append(dict(attempt=attempt,event=event,action=action,delay=delay))
        count = db.conn.execute('SELECT count(*) FROM ledger').fetchone()[0]
        return dict(fault=fault,action=action,writes=count,requests=attempt,trace=log)
    finally:
        db.conn.close()


def scenarios(user, records, p):
    rows = []
    first = records[0]
    for fault, action, writes, requests in [
        ('normal','registered',1,1),('lost','registered',1,1),('temporary','registered',1,2),
        ('replay','registered',1,1),('different','needs_reconciliation',1,1),
        ('lookup_error','needs_reconciliation',0,1),('mismatch','needs_reconciliation',1,1),
        ('outage','exhausted',0,4),('invalid','rejected',0,1)]:
        r = exercise(user,first,p,fault)
        assert (r['action'],r['writes'],r['requests'])==(action,writes,requests), r
        rows.append(r)
    for record in records:
        if record['state']=='needs_review':
            assert not user['can_dispatch'](record,record['packet_id'],record['revision'])
    for change in [dict(issues=['field:tax'],state='needs_review'),dict(revision=2)]:
        r=exercise(user,dict(first,**change),p,'blocked')
        assert r['action']=='blocked' and not r['requests'] and not r['writes']
        r['cause']='revision' if 'revision' in change else 'tax'
        rows.append(r)
    return rows


def run_registration(root, data, digest):
    from IPython.display import display, FileLink
    assert sha256(wire(data)).hexdigest()==digest
    src=root/'dispatch_stage19.py'
    if not src.is_file():
        raise FileNotFoundError('1번과 2번을 먼저 실행하세요.')
    code=src.read_bytes()
    if any(x.strip().startswith(b'raise NotImplementedError') for x in code.splitlines()):
        print('2번 세 곳을 작성한 뒤 2번과 3번을 다시 실행하세요. ZIP을 만들지 않았습니다.')
        return
    user=runpy.run_path(str(src))
    p=freeze(data['reviews'][0]['packet_id'],data['fields'])
    tests=check_policy(user,p)
    rows=scenarios(user,data['reviews'],p)
    h=sha256(code).hexdigest()
    result=dict(stage='registration-v1',synthetic=True,source_sha256=h,inputs_sha256=digest,
                tests=tests,rows=rows)
    dest=root/f'registration-local-{h[:8]}.zip'
    tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('rules/registration.py',code)
        z.writestr('validation.json',json.dumps(result,ensure_ascii=False,allow_nan=False))
    with zipfile.ZipFile(tmp) as z:
        assert z.testzip() is None and z.read('rules/registration.py')==code
    tmp.replace(dest)
    for r in rows:
        print(r.get('cause',r['fault']),r['action'],'· 등록 요청',r['requests'],'회 · DB 최종',r['writes'],'행')
        if r['fault']=='lost':
            print('응답 유실 후 처리 순서',r['trace'])
    print('검사',tests,'건 · 시나리오',len(rows),'건 완료',dest)
    display(FileLink(dest.name))
