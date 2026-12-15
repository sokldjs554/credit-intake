"""Loopback-only, single-organization demonstration receiver for synthetic fixtures."""
import argparse
from contextlib import closing
from datetime import date, datetime, timezone
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import sqlite3
from threading import Lock
from uuid import uuid4

from tools.check_registration import wire

ROUTE = '/v1/registrations'
TEXT = {'case_id','submission_ref','entity_ref','company_name','requested_krw','payload_sha256'}
DATES = {'application_date','fiscal_period_end','tax_valid_until','statement_end'}


def valid(body):
    if type(body) is not dict or set(body) != TEXT | DATES | {'revision','source_document_ids'}:
        return False
    if type(body['revision']) is not int or not 1 <= body['revision'] <= 2**53-1:
        return False
    if not all(type(body[k]) is str and body[k].strip() for k in TEXT | DATES):
        return False
    if not re.fullmatch('[1-9][0-9]*', body['requested_krw']):
        return False
    if not re.fullmatch('[a-zA-Z0-9_-]{1,100}', body['submission_ref']):
        return False
    docs = body['source_document_ids']
    if type(docs) is not list or len(docs)!=5 or not all(type(x) is str and x.strip() for x in docs):
        return False
    if len(set(docs)) != 5:
        return False
    try:
        if not all(date.fromisoformat(body[k]).isoformat()==body[k] for k in DATES):
            return False
        unsigned = {k:v for k,v in body.items() if k!='payload_sha256'}
        return sha256(wire(unsigned)).hexdigest() == body['payload_sha256']
    except ValueError:
        return False


def initialize(path, approved):
    # The trusted fixture is supplied at startup, never by the HTTP caller.
    if not valid(approved):
        raise ValueError('invalid review snapshot')
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS approved (ref TEXT PRIMARY KEY, digest TEXT NOT NULL)')
        db.execute('''CREATE TABLE IF NOT EXISTS registrations (
            ref TEXT PRIMARY KEY, token TEXT UNIQUE NOT NULL, digest TEXT NOT NULL,
            receipt TEXT NOT NULL)''')
        ref = approved['submission_ref']
        db.execute('INSERT OR IGNORE INTO approved VALUES (?,?)',(ref,approved['payload_sha256']))
        if db.execute('SELECT digest FROM approved WHERE ref=?',(ref,)).fetchone()[0]!=approved['payload_sha256']:
            raise ValueError('different frozen snapshot')


def register(path, token, body):
    if not token or not token.strip() or not valid(body):
        return 422, None
    ref, digest = body['submission_ref'], body['payload_sha256']
    with closing(sqlite3.connect(path,timeout=8)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        approved = db.execute('SELECT digest FROM approved WHERE ref=?',(ref,)).fetchone()
        if approved != (digest,):
            return 409, None
        existing = db.execute('SELECT ref,token,digest,receipt FROM registrations WHERE ref=? OR token=?',
                              (ref,token)).fetchall()
        if existing:
            if len(existing)==1 and existing[0][:3]==(ref,token,digest):
                return 200, json.loads(existing[0][3])
            return 409, None
        receipt = dict(case_id=body['case_id'],revision=body['revision'],payload_sha256=digest,
                       registration_id='REG-'+uuid4().hex, registered_at=datetime.now(timezone.utc).isoformat())
        db.execute('INSERT INTO registrations VALUES (?,?,?,?)',(ref,token,digest,json.dumps(receipt)))
        return 201,receipt


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, code, data=None):
        raw = wire(data if data is not None else {'code':str(code)})
        self.send_response(code)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        if self.path != ROUTE:
            return self.respond(404)
        try:
            self.connection.settimeout(5)
            size = int(self.headers.get('Content-Length','0'))
            if not 0<size<=16384:
                raise ValueError
            body = json.loads(self.rfile.read(size))
        except (OSError,ValueError,RecursionError):
            return self.respond(422)
        with self.server.lock:
            self.server.attempts += 1
            attempt = self.server.attempts
        fault = self.server.fault
        if fault in ('outage','lookup_down') or (fault=='temporary' and attempt==1):
            return self.respond(503)
        code, receipt = register(self.server.path,self.headers.get('Idempotency-Key'),body)
        if code==201 and fault in ('drop','wrong_lookup'):
            # The transaction is committed and the connection closes without HTTP headers.
            self.close_connection = True
            return
        self.respond(code,receipt)

    def do_GET(self):
        if not self.path.startswith(ROUTE+'/'):
            return self.respond(404)
        if self.server.fault=='lookup_down':
            return self.respond(503)
        ref = self.path[len(ROUTE)+1:]
        with closing(sqlite3.connect(self.server.path)) as db:
            row = db.execute('SELECT receipt FROM registrations WHERE ref=?',(ref,)).fetchone()
        if not row:
            return self.respond(404)
        receipt = json.loads(row[0])
        if self.server.fault=='wrong_lookup':
            receipt['payload_sha256']='0'*64
        self.respond(200,receipt)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('path')
    parser.add_argument('snapshot')
    parser.add_argument('fault', choices=['none','drop','wrong_lookup','temporary','outage','lookup_down'])
    args = parser.parse_args()
    with open(args.snapshot,encoding='utf-8') as src:
        initialize(args.path,json.load(src))
    with ThreadingHTTPServer(('127.0.0.1',0),Receiver) as server:
        server.path,server.fault=args.path,args.fault
        server.lock,server.attempts=Lock(),0
        print(server.server_port,flush=True)
        server.serve_forever()
