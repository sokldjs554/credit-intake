"""Single-user loopback endpoint. No request-body logs or persistent PDF files."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
import json,mimetypes,sys,os
from urllib.parse import urlsplit
HOST='127.0.0.1:8765'
ROOT=Path(__file__).resolve().parent/'ui'
BUSY=threading.Lock()
reader=None

def infer(raw):
    global reader
    if not BUSY.acquire(False):raise BlockingIOError()
    try:
        if reader is None:
            from runner import Reader
            reader=Reader(os.environ.get('CREDIT_QWEN'))
        return reader.run(raw)
    finally:BUSY.release()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,status,data=b'',mime='text/plain'):
        self.send_response(status)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        try:self.wfile.write(data)
        except OSError:pass
    def do_GET(self):
        if self.headers.get('Host')!=HOST:return self.reply(403)
        rel=urlsplit(self.path).path.lstrip('/') or 'review.html'
        p=(ROOT/rel).resolve()
        if not p.is_relative_to(ROOT) or not p.is_file():return self.reply(404)
        mime={'.js':'application/javascript','.gz':'application/octet-stream'}.get(p.suffix,mimetypes.guess_type(p.name)[0])
        self.reply(200,p.read_bytes(),mime or 'application/octet-stream')
    def do_POST(self):
        if (self.path!='/infer' or self.headers.get('Host')!=HOST or
            self.headers.get('Origin')!='http://'+HOST or self.headers.get('X-Reader')!='121' or
            self.headers.get('Content-Type')!='application/pdf' or self.headers.get('Transfer-Encoding')):
            return self.reply(403)
        try:size=int(self.headers.get('Content-Length','0'))
        except ValueError:return self.reply(400)
        if not 0<size<=25*1024**2:return self.reply(413)
        self.connection.settimeout(25)
        raw=self.rfile.read(size)
        if len(raw)!=size or b'%PDF-' not in raw[:1024]:return self.reply(400)
        try:data=json.dumps(infer(raw),allow_nan=False).encode()
        except BlockingIOError:return self.reply(409)
        except Exception as e:
            print('Inference error:',type(e).__name__,flush=True)
            return self.reply(500)
        self.reply(200,data,'application/json')

if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8765),Handler) as http:
        print('http://'+HOST+' · Ctrl+C to stop',flush=True)
        http.serve_forever()
