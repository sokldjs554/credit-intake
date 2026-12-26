"""Local review receipts. Only opaque content fingerprints persist, never raw PDFs."""
from concurrent.futures import ProcessPoolExecutor, TimeoutError
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import multiprocessing as mp
import re
import socket
import sqlite3
import threading

from .controls import safe_review

def digest(b):
    return hashlib.sha256(b).hexdigest()

def analyze(data):
    try:
        result=safe_review(data)
    except (ValueError, RuntimeError):
        return None
    # Compare the result excluding run time. The client receives evidence transiently.
    result.pop('ms',None)
    return result

class Ledger:
    def __init__(self,path):
        self.path=path
        self.lock=threading.Lock()
        self.active=set()
        with closing(sqlite3.connect(path)) as db:
            db.execute('CREATE TABLE IF NOT EXISTS receipts (key TEXT PRIMARY KEY, source TEXT, result TEXT)')

    def claim(self,key,source):
        with self.lock, closing(sqlite3.connect(self.path)) as db:
            record=db.execute('SELECT source,result FROM receipts WHERE key=?',(key,)).fetchone()
            if record:
                return (200,dict(receipt=record[1],replay=True)) if record[0]==source else (409,{})
            if key in self.active:
                return 409,{}
            self.active.add(key)
            return None

    def release(self,key):
        with self.lock:
            self.active.discard(key)

    def commit(self,key,source,result):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('INSERT INTO receipts VALUES (?,?,?)',(key,source,result))

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,status,**payload):
        body=json.dumps(dict(**payload,registration=False)).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        server=self.server
        self.connection.settimeout(10)
        key=self.headers.get('Idempotency-Key','')
        if self.path!='/review' or not re.fullmatch('[a-zA-Z0-9_-]{1,64}',key):
            return self.reply(400)
        size=self.headers.get('Content-Length','')
        if not re.fullmatch('[0-9]{1,8}',size) or not 1<=int(size)<=8_000_000:
            return self.reply(413)
        if not server.capacity.acquire(blocking=False):
            return self.reply(503)
        try:
            status,payload=self.process_review(key,int(size))
        finally:
            server.capacity.release()
        # The client can retry as soon as the first response byte is visible.
        if status==201 and key in server.disconnect_once:
            server.disconnect_once.remove(key)
            self.connection.shutdown(socket.SHUT_RDWR)
            return
        self.reply(status,**payload)

    def process_review(self,key,size):
        server=self.server
        pdf=self.rfile.read(size)
        if len(pdf)!=size:
            return 400,{}
        source=digest(pdf)
        old=server.ledger.claim(key,source)
        if old:
            return old
        try:
            future=server.pool.submit(analyze,pdf)
            try:
                analysis=future.result(timeout=server.deadline)
            except TimeoutError:
                future.cancel()
                return 504,{}
            except Exception:
                return 500,{}
            if analysis is None:
                return 422,{}
            receipt=digest(json.dumps(analysis,sort_keys=True).encode())
            try:
                server.ledger.commit(key,source,receipt)
            except sqlite3.Error:
                return 503,{}
            return 201,dict(receipt=receipt,review=analysis,replay=False)
        finally:
            server.ledger.release(key)

@contextmanager
def local(path):
    with ProcessPoolExecutor(2,mp_context=mp.get_context('spawn')) as pool:
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as srv:
            srv.pool=pool
            srv.deadline=45
            srv.capacity=threading.BoundedSemaphore(4)
            srv.disconnect_once=set()
            srv.ledger=Ledger(path)
            t=threading.Thread(target=srv.serve_forever,daemon=True)
            t.start()
            try:
                yield srv
            finally:
                srv.shutdown()
                t.join()
