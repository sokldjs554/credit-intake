"""Loopback-only fault injection with a synthetic operator, not bank approval."""
import json,sys,tempfile,threading,sqlite3
from pathlib import Path
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import torch
from serving.registration_http import Receiver,ThreadingHTTPServer,initialize
from serving.dispatch import request,dispatch
from tools.check_registration import wire
from stage86c.engine import Pool,runtime,setup
from .flow import sample,analyze,approve,sha256,inspect,read

STAMP=datetime.fromisoformat('2026-03-12T12:00:00+09:00')
DECISIONS=[0,1,1,1,1]
PLAN={'none':('registered',1,0,1),'drop':('registered',1,1,1),
      'restart':('registered',1,1,1),'temporary':('registered',2,1,1),
      'outage':('exhausted',4,4,0),'wrong_lookup':('needs_reconciliation',1,1,1),
      'lookup_down':('needs_reconciliation',1,1,0),'stale':('blocked',0,0,0),
      'different':('needs_reconciliation',1,0,0),'invalid':('rejected',1,0,0)}

class Mock:
    def __init__(self,path,snapshot):
        self.path=path
        self.snapshot=snapshot
        self.server=None
    def start(self,fault):
        self.stop()
        initialize(self.path,self.snapshot)
        s=self.server=ThreadingHTTPServer(('127.0.0.1',0),Receiver)
        s.path,s.lock,s.attempts,s.fault=self.path,threading.Lock(),0,fault
        self.worker=threading.Thread(target=s.serve_forever,args=(.01,),daemon=True)
        self.worker.start()
    def stop(self):
        if self.server:
            self.server.shutdown()
            self.worker.join()
            self.server.server_close()
            self.server=None
    def count(self):
        with closing(sqlite3.connect(self.path))as db:
            return db.execute('select count(*) from registrations').fetchone()[0]

def exercise(checked):
    snap=checked['snapshot']
    if checked['state']!='ready' or checked['issues'] or not snap:raise ValueError('review')
    review=dict(packet_id=snap['case_id'],revision=snap['revision'],state='ready',issues=[])
    result={}
    for case,goal in list(PLAN.items())+[('concurrent',None)]:
        with tempfile.TemporaryDirectory()as folder:
            m=Mock(Path(folder)/'store.sqlite',snap)
            m.start('drop' if case=='restart' else case)
            def send(method,body,token):
                reply=request(m.server.server_port,method,body,token)
                if case=='restart' and method=='POST' and reply[0]==0:m.start('none')
                return reply
            try:
                if case=='concurrent':
                    with ThreadPoolExecutor(max_workers=4)as pool:
                        items=list(pool.map(lambda _:send('POST',snap,'key88'),range(8)))
                    codes=sorted(a for a,b in items)
                    count=len({b['registration_id'] for a,b in items})
                    if codes!=[200]*7+[201] or count!=1 or m.count()!=1:raise AssertionError('dedup')
                    result[case]=dict(statuses=codes,registrations=count,rows=m.count())
                    continue
                data=dict(snap)
                if case=='invalid':data['requested_krw']='-1'
                if case=='different':
                    data.pop('payload_sha256')
                    data['requested_krw']='1'
                    data['payload_sha256']=sha256(wire(data)).hexdigest()
                delays=[]
                state=dispatch(dict(review,revision=0) if case=='stale' else review,wire(data),
                               'key88',send,wait=delays.append)
                if (state['action'],state['posts'],state['gets'],m.count())!=goal:raise AssertionError(case)
                result[case]=dict(state,rows=m.count(),delays=delays)
            finally:m.stop()
    return result

def run(root):
    torch.set_num_threads(1)
    data=sample()
    with Pool()as pool:
        report=analyze(data,setup(root),pool,runtime())
    proposed=inspect(read(data),report['proposals'],STAMP)
    # This is a test fixture with an explicit simulated review, outside the predictor.
    ok=approve(data,report,DECISIONS,STAMP)
    return dict(model=report,raw_issues=inspect(read(data),report['raw'],STAMP)['issues'],precheck=proposed['issues'],simulated_review=DECISIONS,
                overrides=sum(a!=b for a,b in zip(report['proposals'],DECISIONS,strict=True)),
                approved_fixture=ok,faults=exercise(ok),external_registration=False)

if __name__=='__main__':
    obj=run(Path(sys.argv[1] if sys.argv[1:] else 'local'))
    print(json.dumps(obj,ensure_ascii=False,indent=2))
