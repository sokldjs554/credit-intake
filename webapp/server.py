"""Loopback-only review UI. External PDFs are ephemeral and can never be dispatched."""
import argparse,base64,json,secrets,tempfile,threading,time
from contextlib import closing
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
import pypdfium2 as pdfium

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/'webapp'
REC=ROOT/'records/21'
PRINT=ROOT/'records/ui-127'
LIMIT=25*1024*1024
LOCK=threading.Lock()
STATE={'status':'loading'}
SAMPLES=None
PL=None
NUMBER_READER=None
ACTIVE=None
NAMES={'H07':'기업번호 오독','H02':'타사 신청서 혼입','H03':'만료된 증명서','H06':'쪽 번호 가림','N01':'숫자 재판독','N05':'타사 등록증','N08':'매출 단위 누락'}


def print_edition():
    # One edition per server. A new layout must never reuse old predictions or weights.
    if SAMPLES is None:
        return False
    anchor=SAMPLES/'H07'/'input.pdf'
    return (anchor.is_file() and sha256(anchor.read_bytes()).hexdigest()==
            json.loads((PRINT/'index.json').read_text())['H07']['sha256'])


def manifest():
    if print_edition():
        return {item['sha256']:k for k,item in json.loads((PRINT/'index.json').read_text()).items()}
    return {d['sha256']:d['key'] for p in [REC,REC/'number']
            for d in json.loads((p/'manifest.json').read_text())['cases']}


def sample(key):
    if key not in NAMES:
        raise ValueError
    raw=(SAMPLES/key/'input.pdf').read_bytes()
    if manifest().get(sha256(raw).hexdigest())!=key:
        raise ValueError('sample mismatch')
    return raw


def pictures(data, *, full=False):
    out=[]
    with closing(pdfium.PdfDocument(data)) as pdf:
        if not 1<=len(pdf)<=20:
            raise ValueError('pages')
        for i in range(len(pdf)):
            with closing(pdf[i]) as pg:
                w,h=pg.get_size()
                if not (5<w<5000 and 5<h<5000):
                    raise ValueError('paper size')
                with closing(pg.render(scale=3 if full else min(672/w,940/h))) as bitmap:
                    image=bitmap.to_pil().convert('RGB').copy()
                buf=BytesIO()
                if full:
                    image.save(buf,'WEBP',lossless=True,method=1)
                else:
                    image.save(buf,'JPEG',quality=89)
                mime='webp' if full else 'jpeg'
                out.append(f'data:image/{mime};base64,'+base64.b64encode(buf.getvalue()).decode())
    return out


def example(key,data):
    if print_edition():
        if key not in NAMES:
            raise ValueError('unknown case')
        r=json.loads((PRINT/(key+'.json')).read_text(encoding='utf-8'))
        if sha256(data).hexdigest()!=r['sha256']:
            raise ValueError('different PDF')
        item=dict(key=key,live=False,edition=127,pages=pictures(data,full=True),result=r)
        if key=='H02':
            # Both decisions must preserve the stored prediction and its page coverage.
            item['checks']={
                page:validate_quarantine(deepcopy(r),page,'신청서 분리')['adapted']
                for page in (1,4)
            }
        return item
    r=json.loads((REC/'h07_replay.json').read_text()) if key=='H07' else next(
        x['result'] for x in json.loads(((REC/'number' if key.startswith('N') else REC)/'results.json').read_text())['records'] if x['key']==key)
    return dict(key=key,live=False,pages=pictures(data),result=r)


def warmup(cache,lang,ocr=None,demo=False):
    global PL, NUMBER_READER
    NUMBER_READER=None
    PL=None
    try:
        from serving.intake import Pipeline
        if ocr or demo:
            from serving.digits41 import cpu_model
            path=ROOT/'models/synthetic-digits.onnx' if demo else ocr
            NUMBER_READER=(cpu_model(path,fixture=demo),'합성 CNN' if demo else '40 FP32')
        PL=Pipeline(cache,lang,(PRINT if print_edition() else REC)/'heads.json')
        STATE.update(status='ready')
    except Exception as exc:
        STATE.update(status='error',error=type(exc).__name__)
        print('Model load failed:',exc,flush=True)


def validate_quarantine(result,page,reason):
    from serving.intake import KINDS
    from rules.packet_review import review
    if not isinstance(reason,str) or not reason.strip() or len(reason)>160:
        raise ValueError('reason')
    docs=result['docs']
    matches=[d for d in docs if d['range']['first']==page]
    if len(matches)!=1 or matches[0]['adapted']['joint']!=0:
        raise ValueError('range')
    # Use the original ranges with the excluded part present in the page coverage check.
    from serving.intake import inspect_fields
    from rules.packet_review import document_issues
    items=[]
    for doc in docs:
        index=doc['adapted']['joint']
        items.append(dict(kind=KINDS[index] if index>=0 else 'unknown',
                          range=doc['range'],rows=doc['rows'],reason=reason.strip(),
                          disposition='quarantined' if doc==matches[0] else 'included'))
    if document_issues(items):
        raise ValueError('remaining documents')
    kept=[d for d in items if d['disposition']=='included']
    errors,fields=inspect_fields(kept,datetime.fromisoformat(result['received_at']))
    from serving.crosscheck import problems
    errors.extend(problems(kept))
    key=result['adapted']['packet_id']
    state,issues=review(items,len(result['split']['raw']),key,2,dict(packet_id=key,revision=2,issues=errors))
    result['adapted']=dict(packet_id=key,revision=2,state=state,issues=issues,fields=fields)
    result['quarantine']=dict(page=page,reason=reason.strip())
    return result


def analyze(raw):
    from serving.numeric_review import reread
    from tools.field_trial import render
    from tools.demo_split import make_pdf
    from serving.split_pdf import split_pdf
    from tools.intake_trial import STAMP
    if not raw.startswith(b'%PDF-'):
        raise ValueError('PDF')
    start=time.perf_counter()
    key=manifest().get(sha256(raw).hexdigest())
    from pypdf import PdfReader
    if PdfReader(BytesIO(raw),strict=True).is_encrypted:
        raise ValueError('encrypted')
    full=bool(key and print_edition())
    pages=pictures(raw,full=full)
    if not key:
        split,_=split_pdf(make_pdf(render(raw)),PL.session)
        result=dict(split=split,docs=[],adapted=dict(state='needs_review',issues=['external'],revision=1))
        return dict(key='external',live=True,pages=pages,result=result,ms=round((time.perf_counter()-start)*1000))
    initial,_=PL.analyze(raw,STAMP,print_layout=full)
    result=reread(raw,initial)
    if NUMBER_READER is not None:
        from serving.crosscheck import apply
        apply(raw,result,NUMBER_READER)
    if full:
        from serving.statement_reader import read_tables
        result['ledger']=read_tables(raw,result)
    result['previous']=initial['adapted']
    return dict(key=key,live=True,edition=127 if full else 21,pages=pages,result=result,ms=round((time.perf_counter()-start)*1000))


def register(record):
    from tools.registration_trial import Receiver
    from serving.dispatch import dispatch
    from tools.check_registration import wire
    from serving.intake import payload
    from rules.registration import same_receipt
    result=record['result']
    if record['key']=='external' or result['adapted']['state']!='ready':
        raise ValueError('review')
    if 'receipt' in record:
        return record['receipt']
    cleaned=dict(result)
    if result.get('quarantine'):
        cleaned['docs']=[d for d in result['docs'] if d['range']['first']!=result['quarantine']['page']]
    p=payload(cleaned)
    if result['adapted']['revision']==2:
        p.pop('payload_sha256')
        p.update(revision=2,source_document_ids=['v2-'+x for x in p['source_document_ids']])
        p['payload_sha256']=sha256(wire(p)).hexdigest()
    ref=p['submission_ref']
    path=LEDGER/ref
    path.mkdir(exist_ok=True)
    server=Receiver(path,p)
    try:
        server.start('drop')
        receipt={}
        def send(method,body,key):
            code,response=server.call(method,body,key)
            if same_receipt(p,response):
                receipt.update(response)
            return code,response
        trial=dispatch(result['adapted'],wire(p),'local-'+ref,send)
        if trial['action']!='registered' or not receipt:
            raise ValueError('reconcile')
        record['receipt']=dict(trace=trial,receipt=receipt,rows=server.count())
        return record['receipt']
    finally:
        server.stop()


def expire():
    global ACTIVE
    with LOCK:
        if ACTIVE and ACTIVE['until']<=time.monotonic():
            ACTIVE=None


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,data,status=200,kind='application/json'):
        b=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(b)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path=urlsplit(self.path).path
        if path=='/PretendardVariable.woff2':
            return self.reply((WEB/path[1:]).read_bytes(),kind='font/woff2')
        if path=='/style.css':
            font=b'@font-face{font-family:PrintSans;font-weight:45 920;src:url(/PretendardVariable.woff2) format("woff2")}'
            return self.reply(font+(WEB/'style.css').read_bytes(),kind='text/css')
        if path in ['/','/app.js']:
            kind={'/':'text/html; charset=utf-8','/app.js':'text/javascript'}[path]
            return self.reply((WEB/('index.html' if path=='/' else path[1:])).read_bytes(),kind=kind)
        if path=='/state':
            return self.reply(STATE)
        if path.startswith('/example/') or path.startswith('/pdf/'):
            key=path.split('/')[-1]
            if key in NAMES:
                raw=sample(key)
                if path.startswith('/pdf/'):
                    return self.reply(raw,kind='application/pdf')
                with LOCK:
                    return self.reply(example(key,raw))
        self.reply({},404)

    def do_POST(self):
        global ACTIVE
        if self.headers.get('X-Review')!='local' or self.path not in ['/analyze','/register','/quarantine','/clear','/part']:
            return self.reply({},403)
        if self.path!='/clear' and STATE['status']!='ready':
            return self.reply(dict(error='아직 모델을 준비하고 있습니다.'),503)
        try:
            size=int(self.headers.get('Content-Length','0'))
        except ValueError:
            return self.reply({},400)
        if not 0<=size<=LIMIT:
            return self.reply(dict(error='25 MiB 이하 PDF를 선택하세요.'),413)
        self.connection.settimeout(30)
        raw=self.rfile.read(size)
        with LOCK:
            try:
                if self.path=='/analyze':
                    ACTIVE=None
                    record=analyze(raw)
                    if record['key']!='external':
                        record.update(token=secrets.token_hex(16),until=time.monotonic()+900)
                        ACTIVE=record
                    return self.reply(record)
                body=json.loads(raw)
                if not ACTIVE or ACTIVE['until']<=time.monotonic() or body.get('token')!=ACTIVE['token']:
                    return self.reply(dict(error='접수가 바뀌었거나 만료됐습니다. 다시 분석하세요.'),409)
                if self.path=='/clear':
                    ACTIVE=None
                    return self.reply({})
                if body.get('revision')!=ACTIVE['result']['adapted']['revision']:
                    return self.reply(dict(error='이전 검수 버전입니다.'),409)
                if self.path=='/part':
                    from pypdf import PdfReader,PdfWriter
                    doc=next(x for x in ACTIVE['result']['docs'] if x['range']['first']==body['page'])
                    limits=doc['range']
                    key=ACTIVE['key']
                    source=(SAMPLES/key/'input.pdf').read_bytes()
                    if manifest().get(sha256(source).hexdigest())!=key:
                        raise ValueError
                    reader=PdfReader(BytesIO(source))
                    writer=PdfWriter()
                    for i in range(limits['first']-1,limits['last']):
                        writer.add_page(reader.pages[i])
                    buf=BytesIO()
                    writer.write(buf)
                    return self.reply(buf.getvalue(),kind='application/pdf')
                if self.path=='/quarantine':
                    if ACTIVE['key']!='H02' or 'receipt' in ACTIVE or 'quarantine' in ACTIVE['result']:
                        raise ValueError
                    validate_quarantine(ACTIVE['result'],body['page'],body['reason'])
                    return self.reply(ACTIVE)
                if body.get('confirmed') is not True:
                    raise ValueError
                return self.reply(register(ACTIVE))
            except (BrokenPipeError,ConnectionResetError):
                return
            except Exception as exc:
                reason='PDF 형식, 암호 설정과 쪽 수(1~20)를 확인하세요.' if self.path=='/analyze' else '검수 상태와 변경 사유를 확인하세요.'
                self.reply(dict(error=reason,code=type(exc).__name__),422)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('cache',type=Path)
    p.add_argument('tessdata',type=Path)
    p.add_argument('samples',type=Path)
    p.add_argument('--port',type=int,default=8840)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--ocr40',type=Path)
    mode.add_argument('--synthetic-ocr',action='store_true')
    args=p.parse_args()
    SAMPLES=args.samples
    sample('H07')
    with tempfile.TemporaryDirectory() as tmp,ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as http:
        LEDGER=Path(tmp)
        threading.Thread(target=warmup,args=(args.cache,args.tessdata,args.ocr40,args.synthetic_ocr),daemon=True).start()
        http.timeout=5
        print('http://127.0.0.1:'+str(http.server_port),flush=True)
        try:
            while True:
                http.handle_request()
                expire()
        except KeyboardInterrupt:
            pass
