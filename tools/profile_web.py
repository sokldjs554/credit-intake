"""Time a fresh single-user server on the loopback interface, excluding user think time."""
from http.client import HTTPConnection
import json
from pathlib import Path
import subprocess,sys,time,threading,statistics
import psutil


def bench(cache,tessdata,samples,dest):
    start=time.perf_counter()
    proc=subprocess.Popen([sys.executable,'-m','webapp.server',cache,tessdata,samples,'--port','0'],
                          stdout=subprocess.PIPE,text=True)
    try:
        port=int(proc.stdout.readline().strip().split(':')[-1])
        def api(path,body=None):
            c=HTTPConnection('127.0.0.1',port,timeout=90)
            try:
                content=body if isinstance(body,bytes) else json.dumps(body).encode()
                c.request('GET' if body is None else 'POST',path,content,{'X-Review':'local'})
                response=c.getresponse()
                output=json.loads(response.read())
                if response.status!=200:
                    raise ValueError(output)
                return output
            finally:
                c.close()
        status=api('/state')['status']
        initial=status
        while status=='loading' and time.perf_counter()-start<120:
            time.sleep(.15)
            status=api('/state')['status']
        assert status=='ready'
        ready=round((time.perf_counter()-start)*1000)
        server=psutil.Process(proc.pid)
        def rss():
            total=0
            for process in [server,*server.children(recursive=True)]:
                try: total+=process.memory_info().rss
                except psutil.Error: pass
            return round(total/1048576,1)
        def profile(name):
            data=(samples/name/'input.pdf').read_bytes()
            before=rss()
            memory=[before]
            stop=threading.Event()
            def loop():
                while not stop.wait(.025):memory.append(rss())
            monitor=threading.Thread(target=loop)
            monitor.start()
            try:
                start=time.perf_counter()
                result=api('/analyze',data)
                analyzed=time.perf_counter()
                r=result['result']
                stages=r.get('timing_ms',{})
                receipt=None
                if r['adapted']['state']=='ready':
                    receipt=api('/register',dict(confirmed=True,revision=1,token=result['token']))
                    assert receipt['rows']==1
                end=time.perf_counter()
            finally:
                stop.set()
                monitor.join()
            rec=dict(sample=name,decision=r['adapted']['issues'],ms_analysis=round(1000*(analyzed-start),1),
                     ms_total=round(1000*(end-start),1),ms_split=stages['split'],
                     rss_initial=before,rss_peak=max(memory),samples=len(memory),
                     receipt=receipt['trace']['trace'][0]['event'] if receipt else None)
            print(rec,flush=True)
            return rec
        rows=[profile(n) for _ in range(3) for n in ['H07','H02','H06']]
        summary={}
        for n in ('H07','H02','H06'):
            group=[r for r in rows if r['sample']==n]
            summary[n]={k:statistics.median(x[k] for x in group)
                        for k in ['ms_split','ms_analysis','ms_total','rss_peak']}
        dest.write_text(json.dumps(dict(initial=initial,ready_ms=ready,rows=rows,summary=summary),
                                   indent=2)+'\n')
    finally:
        proc.terminate()
        proc.wait(timeout=10)


if __name__=='__main__':
    bench(*map(Path,sys.argv[1:]))
