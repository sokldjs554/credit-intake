"""Repeatable loopback HTTP integration trials. Uses file-backed SQLite in temporary folders."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Barrier

from rules.registration import same_receipt
from serving.dispatch import request, dispatch
from tools.recheck_registration import DIR, ROOT, replay, verified_inputs, freeze, wire


def changed(payload, **values):
    other = dict(payload,**values)
    other.pop('payload_sha256')
    return dict(other,payload_sha256=sha256(wire(other)).hexdigest())


class Receiver:
    def __init__(self, folder, approved):
        self.db = Path(folder)/'receiver.db'
        self.source = Path(folder)/'frozen.json'
        self.source.write_bytes(wire(approved))
        self.process = None

    def stop(self):
        if self.process:
            self.process.terminate()
            self.process.wait(timeout=10)
            self.process.stdout.close()
            self.process = None

    def start(self, fault):
        self.stop()
        self.process = subprocess.Popen([sys.executable,'-m','serving.registration_http',
                                        str(self.db),str(self.source),fault],
                                        cwd=ROOT,stdout=subprocess.PIPE,text=True)
        self.port = int(self.process.stdout.readline())

    def call(self, method, payload, key):
        return request(self.port,method,payload,key)

    def count(self):
        with closing(sqlite3.connect(self.db)) as db:
            return db.execute('SELECT count(*) FROM registrations').fetchone()[0]


# name, receiver fault, expected final action, POSTs, GETs, final rows
PLAN = [
    ('normal','none','registered',1,0,1),
    ('lost','drop','registered',1,1,1),
    ('restart','drop','registered',1,1,1),
    ('temporary','temporary','registered',2,1,1),
    ('outage','outage','exhausted',4,4,0),
    ('lookup_error','lookup_down','needs_reconciliation',1,1,0),
    ('mismatch','wrong_lookup','needs_reconciliation',1,1,1),
    ('replay','none','registered',1,0,1),
    ('different','none','needs_reconciliation',1,0,1),
    ('invalid','none','rejected',1,0,0),
    ('stale','none','blocked',0,0,0),
    ('tax','none','blocked',0,0,0),
    ('old_body','none','needs_reconciliation',1,0,0),
]


def one(test, inputs):
    name, fault, action, posts, gets, writes = test
    original = freeze('F01',inputs['fields'])
    approved = original
    review = inputs['reviews'][0]
    key = 'demo-F01'
    payload = original
    if name in ('stale','old_body'):
        # Version 2 is the current receiver snapshot. Use a version 1 decision or stale sender.
        approved = changed(original,revision=2,source_document_ids=[f'F01-2-{j}' for j in range(1,6)])
        if name=='stale':
            payload = approved
    if name=='tax':
        review = dict(review,state='needs_review',issues=['field:tax'])
    if name=='invalid':
        payload = dict(original,requested_krw='-1')
    if name=='different':
        payload = changed(original,requested_krw='1')
    frozen = wire(payload)
    delays = []
    with tempfile.TemporaryDirectory() as folder:
        server = Receiver(folder,approved)
        try:
            server.start(fault)
            prior = None
            if name in ('replay','different'):
                code, prior = server.call('POST',approved,key)
                assert code==201
            before = server.count()
            restarted = False
            def transport(method, data, token):
                nonlocal restarted
                assert wire(data)==frozen and token==key
                status, body = server.call(method,data,token)
                if name=='restart' and method=='POST' and status==0:
                    assert server.count()==1
                    server.start('none')
                    restarted = True
                return status,body
            out = dispatch(review,frozen,key,transport,wait=delays.append)
            total = server.count()
            assert (out['action'],out['posts'],out['gets'],total)==(action,posts,gets,writes), (name,out,total)
            if name=='restart':
                assert restarted
            if name in ('lost','restart','mismatch'):
                assert [t['status'] for t in out['trace']]==[0,200]
            if name=='outage':
                assert delays==[1,5,25]
            if name=='temporary':
                assert delays==[1]
            if total:
                # Inspect committed state separately from the client's potentially faulty response.
                with closing(sqlite3.connect(server.db)) as db:
                    saved = json.loads(db.execute('SELECT receipt FROM registrations').fetchone()[0])
                assert same_receipt(approved,saved)
                if prior:
                    assert prior==saved
            return dict(name=name,before=before,rows=total,restarted=restarted,delays=delays,**out)
        finally:
            server.stop()


def burst(inputs):
    p = freeze('F01',inputs['fields'])
    with tempfile.TemporaryDirectory() as folder:
        receiver = Receiver(folder,p)
        try:
            receiver.start('none')
            gate = Barrier(8,timeout=10)
            def send(_):
                gate.wait()
                return receiver.call('POST',p,'demo-F01')
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(send,range(8)))
            codes = sorted(code for code,_ in results)
            ids = {r['registration_id'] for _,r in results}
            assert all(same_receipt(p,r) for _,r in results)
            assert codes==[200]*7+[201] and len(ids)==receiver.count()==1
            return dict(posts=8,statuses=codes,registration_ids=len(ids),rows=receiver.count())
        finally:
            receiver.stop()


def evaluate():
    report = replay()
    inputs = verified_inputs()
    result = dict(synthetic=True,real_http='127.0.0.1',simulated_backoff=True,
                  submission_sha256=sha256((DIR/'submission.json').read_bytes()).hexdigest(),
                  tests=report['tests'],scenarios=len(report['rows']),
                  trials=[one(test,inputs) for test in PLAN],burst=burst(inputs))
    return result


if __name__=='__main__':
    result = evaluate()
    output = Path(sys.argv[1]) if len(sys.argv)>1 else DIR/'http.json'
    raw = json.dumps(result,ensure_ascii=False,indent=2)+'\n'
    if output.exists() and output.read_text()!=raw:
        raise ValueError('different trial results')
    output.write_text(raw)
    for t in result['trials']:
        print(t['name'],t['action'],t['posts'],t['gets'],t['rows'])
    print(result['burst'])
