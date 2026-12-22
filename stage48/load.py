"""Reproducible loopback client. Run after other CPU experiments finish."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import http.client
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Event,Thread
from time import perf_counter

import psutil
from .packets import packets
from .service import local

def request(srv,key,data):
    start=perf_counter()
    with closing(http.client.HTTPConnection(*srv.server_address,timeout=65)) as conn:
        conn.request('POST','/review',data,{'Idempotency-Key':key})
        response=conn.getresponse()
        answer=json.loads(response.read())
        if answer['registration'] is not False:
            raise RuntimeError('unsafe state')
        return response.status,answer,round(1000*(perf_counter()-start),2)

def memory(stop,samples):
    proc=psutil.Process()
    while not stop.is_set():
        total=0
        for p in [proc]+proc.children(recursive=True):
            try:
                total+=p.memory_info().rss
            except psutil.Error:
                continue
        samples.append(total/1048576)
        stop.wait(.02)

def performance(srv,dataset):
    ref={}
    # Warm all documents and capture separate, unscored reference signatures.
    for i,pdf in dataset:
        code,result,_=request(srv,'warm'+str(i),pdf)
        if code!=201 or result['review']['state']!='review_only':
            raise RuntimeError('warmup')
        ref[i]=result['receipt']
    rows=[]
    groups={}
    for level in (1,2,4):
        stop=Event()
        samples=[]
        monitor=Thread(target=memory,args=(stop,samples),daemon=True)
        monitor.start()
        def call(pair):
            j,(i,data)=pair
            code,body,ms=request(srv,f'load-{level}-{j}',data)
            return dict(concurrency=level,packet=i,status=code,ms=ms,
                        match=body.get('receipt')==ref[i] and not body.get('replay'))
        start=perf_counter()
        try:
            with ThreadPoolExecutor(level) as clients:
                rows.extend(clients.map(call,enumerate(dataset*2)))
        finally:
            seconds=perf_counter()-start
            stop.set()
            monitor.join()
        groups[level]=dict(seconds=round(seconds,4),peak_tree_mib=round(max(samples),2),samples=len(samples))
        print(level,groups[level],flush=True)
    return rows,groups

def faults(srv,data):
    codes={}
    codes['malformed']=request(srv,'bad',b'%PDF-invalid')[0]
    codes['empty']=request(srv,'empty',b'')[0]
    with ThreadPoolExecutor(2) as pool:
        codes['simultaneous']=sorted(pool.map(lambda _:request(srv,'same',data)[0],range(2)))
    codes['changed_input']=request(srv,'same',data+b'\n')[0]
    srv.disconnect_once.add('lost')
    try:
        request(srv,'lost',data)
        codes['dropped']=False
    except http.client.RemoteDisconnected:
        codes['dropped']=True
    codes['retry']=request(srv,'lost',data)[0]
    srv.deadline=.001
    codes['deadline']=request(srv,'slow',data)[0]
    srv.deadline=45
    codes['retry_slow']=request(srv,'slow',data)[0]
    # Exhaust admission slots deliberately instead of depending on timing.
    for _ in range(4):
        srv.capacity.acquire()
    try:
        codes['busy']=request(srv,'full',data)[0]
    finally:
        for _ in range(4):
            srv.capacity.release()
    codes['retry_full']=request(srv,'full',data)[0]
    return codes

def run(cache,out):
    data=list(packets(cache))
    with TemporaryDirectory() as tmp:
        db=Path(tmp)/'review.sqlite'
        with local(db) as srv:
            rows,groups=performance(srv,data)
            codes=faults(srv,data[-1][1])
        with local(db) as restarted:
            codes['restart']=request(restarted,'lost',data[-1][1])[0]
        with closing(sqlite3.connect(db)) as conn:
            codes['committed']=conn.execute('SELECT COUNT(*) FROM receipts').fetchone()[0]
            codes['invalid_writes']=conn.execute("SELECT COUNT(*) FROM receipts WHERE key IN ('bad','empty')").fetchone()[0]
        expected=dict(malformed=422,empty=413,simultaneous=[201,409],changed_input=409,dropped=True,
                      retry=200,deadline=504,retry_slow=201,busy=503,retry_full=201,restart=200,
                      committed=46,invalid_writes=0)
        checks={k:v==codes[k] for k,v in expected.items()}
        with out.open('x') as stream:
            json.dump(dict(load=rows,groups=groups,codes=codes,checks=checks),stream,indent=2)
        if not all(checks.values()):
            raise RuntimeError('check fault events')
        print(codes)

if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
