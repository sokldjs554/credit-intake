"""Exercise local kit, model import safety and user-consented regrouping."""
import io,json,shutil,sys,zipfile
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from stage130 import local

def http(payload,origin='http://127.0.0.1:8765'):
    class Client:
        data=b''
        def sendall(self,b):self.data+=bytes(b)
        def makefile(self,*args):
            headers=('POST /infer HTTP/1.1\r\nHost: 127.0.0.1:8765\r\nOrigin: '+origin+
                     '\r\nX-Reader: 121\r\nContent-Type: application/pdf\r\nContent-Length: '+str(len(payload))+'\r\n\r\n')
            return io.BytesIO(headers.encode()+payload)
        def settimeout(self,value):pass
    client=Client()
    local.Handler(client,('',1234),None)
    head,body=client.data.split(b'\r\n\r\n',1)
    return int(head.split()[1]),body

def check(root,work):
    if not (work/'testq').exists():
        import subprocess,fitz,tempfile
        with fitz.open(work/'related.pdf') as doc:
            doc.select([0,1])
            doc.save(work/'smoke.pdf')
        with tempfile.TemporaryDirectory() as temp:
            with zipfile.ZipFile(root/'ai/credit-local.zip') as kit:
                for name in ('local.py','runner.py','adapter.pt','probe.pt'):kit.extract(name,temp)
            result=subprocess.check_output([sys.executable,'-c',
                'import sys,json,pathlib,local; print(json.dumps(local.infer(pathlib.Path(sys.argv[1]).read_bytes())))',
                str((work/'smoke.pdf').resolve())],cwd=temp)
            (work/'testq').write_bytes(result)
    code=(work/'testq').read_text().strip().splitlines()[-1]
    cached=json.loads(code)
    assert cached['pages']==2
    assert http(b'%PDF-','https://other.test')[0]==403
    assert http(b'x')[0]==400
    assert http(b'')[0]==413
    with zipfile.ZipFile(root/'ai/credit-local.zip') as kit:
        assert kit.testzip() is None
        assert kit.read('ui/models.js')==(root/'models.js').read_bytes()
    with zipfile.ZipFile(root/'ai/credit-gpu.zip') as gpu:
        nb=json.loads(gpu.read('credit-vlm.ipynb'))
        for i,c in enumerate(nb['cells'][1:]):
            compile(''.join(c['source']),str(i),'exec')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for width in [1320,390,320,900]:
            page=browser.new_page(viewport=dict(width=width,height=844))
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.set_default_timeout(5500)
            page.on('dialog',lambda d:d.accept())
            local_mode=width==900
            host='127.0.0.1:8765' if local_mode else 'fixture.test'
            def route(r):
                url=urlsplit(r.request.url)
                assert url.netloc==host
                if r.request.method=='POST':
                    assert local_mode and r.request.post_data_buffer==(work/'smoke.pdf').read_bytes()
                    # Browser/HTTP wiring replay; independent Qwen CPU execution saved above.
                    local.infer=lambda raw:cached
                    status,body=http(r.request.post_data_buffer)
                    return r.fulfill(status=status,body=body,content_type='application/json')
                path=root/url.path[1:]
                if path.is_file():return r.fulfill(path=path)
                return r.fulfill(status=404,body='')
            page.route('**/*',route)
            page.goto(('http://' if local_mode else 'https://')+host+'/review.html?upload')
            def upload(name):
                page.locator('#file').set_input_files(work/(name+'.pdf'))
                page.wait_for_selector('.work',timeout=120000)
                assert page.evaluate('info.pairs.every(p=>p.cnn!==null&&!p.vlm)')
                page.locator('[data-act=model]').first.click()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            def attach(value):
                page.locator('#vlm').set_input_files(dict(name='result.json',mimeType='application/json',buffer=json.dumps(value).encode()))
                page.wait_for_timeout(300);assert page.evaluate('!pendingVLM')
            if local_mode:
                upload('smoke')
                page.click('#connect summary')
                page.click('[data-do=run]')
                page.wait_for_timeout(300);assert page.evaluate('info.vlm?.via==="PC 직접 실행"')
                assert page.evaluate('info.pairs[0].vlm.decision')==cached['rows'][0]['decision']
            else:
                upload('related')
                raw=json.loads((work/'related.vlm.json').read_bytes())
                for bad in [cached,dict(raw,sha256='0'*64),dict(raw,rows=raw['rows'][:-1]),
                            dict(raw,rows=[dict(raw['rows'][0],decision=9)]+raw['rows'][1:])]:
                    attach(bad)
                    assert page.evaluate('!info.vlm && info.message.length>0')
                attach(raw)
                assert page.evaluate('info.pairs.every(p=>!!p.vlm)')
                page.click('[data-do=boundary]')
                page.locator('[data-act=model]').first.click()
                page.click('#explain summary')
                page.click('[data-src=cnn]')
                assert page.evaluate('docs.length===5 && docs[1].end===2 && !cuts[2]')
                page.locator('[data-act=model]').first.click()
                page.click('#explain summary')
                page.click('[data-src=rule]')
                assert page.evaluate('docs.length===6')
                with page.expect_download() as dl:page.click('#save')
                data=json.loads(dl.value.path().read_bytes())
                assert len(data['source']['pairs'])==5 and data['source']['vlm']['via']=='JSON 연결'
                if width in [1320,390]:page.screenshot(path=str(work/(str(width)+'.png')))
                upload('smoke')
                assert page.evaluate('!info.vlm&&!info.actions')
            assert not errors,errors
            print(width,'OK',flush=True)
            page.close()
        browser.close()
if __name__=='__main__':check(*map(Path,sys.argv[1:]))
