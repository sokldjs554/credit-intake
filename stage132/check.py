"""Regression suite for the browser reader. Intercept requests in memory, no preview server."""
from pathlib import Path
from urllib.parse import urlsplit
import json,sys,shutil,fitz
from playwright.sync_api import sync_playwright
from tools.check_browser_reader import make,packet

def run(root,out):
    out.mkdir(exist_ok=True)
    def serve(r):
        u=urlsplit(r.request.url)
        assert u.netloc=='fixture.test' and r.request.method=='GET'
        f=root/u.path.lstrip('/')
        if f.is_file():return r.fulfill(path=f)
        return r.fulfill(status=404,body='')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for w,h in [(1360,850),(390,844),(320,700),(768,960),(1024,768)]:
            page=browser.new_page(viewport={'width':w,'height':h},is_mobile=w<=768,has_touch=w<=768)
            page.route('**/*',serve)
            errors=[]
            page.on('pageerror',lambda e:(print(str(e)),errors.append(str(e))))
            page.on('dialog',lambda d:d.accept())
            page.set_default_timeout(5000)
            page.goto('https://fixture.test/review.html')
            def hit(sel):
                loc=page.locator(sel).first
                if w<=768:loc.tap()
                else:loc.click()
            def snap(name):
                page.evaluate('document.fonts.ready')
                page.wait_for_timeout(220)
                page.screenshot(path=str(out/f'{w}-{name}.jpg'),quality=90)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(name,w)
            page.wait_for_selector('.fieldview')
            snap('first')
            assert page.evaluate("num===3&&info.stored&&focus.value==='720303'&&document.querySelector('#done').disabled")
            assert not page.locator('#val2').input_value()
            assert page.locator('[data-act=choose]').all_text_contents()==['720303','120303']
            assert page.locator('#canvas .mark').bounding_box()['y']<h
            hit('#analysis')
            assert '실행하지 않았습니다' in page.locator('#models').inner_text()
            hit('#close')
            hit('#issues summary')
            hit('[data-act=compare]')
            assert page.evaluate("num===0 && focus.page===0")
            hit('[aria-label="다음 서류"]')
            hit('[data-do=hold]')
            assert page.evaluate("current().status==='hold'")
            hit('#split')
            assert '분리 유지' in page.locator('[data-act=split]').inner_text()
            snap('pair')
            assert page.evaluate('num===3&&docs.length===6&&pages.length===15')
            hit('.mobileProof button' if w<=600 else '.side .sheet')
            hit('[data-act=magnify]');hit('#close')
            hit('[data-act=join]')
            assert page.evaluate('docs.length===5&&!cuts[3]')
            hit('[data-act=undo]')
            assert page.evaluate('docs.length===6&&!!cuts[3]')
            hit('[data-act=hold]');hit('[data-act=split]')
            hit('[data-view=groups]');snap('groups')
            hit('[data-act=pair][data-n="3"]')
            hit('[data-act=join]')
            assert '연결 유지' in page.locator('[data-act=join]').inner_text()
            hit('[data-act=split]')
            hit('[data-view=groups]')
            hit('[data-act=inspect][data-n="3"]')
            assert page.evaluate("current().fields[2].options.length===2&&current().fields[2].value===''")
            snap('field')
            for k in ['상호','신청일','신청금액','기업번호']:
                hit(f'[aria-label="{k} 원문"]')
                assert page.evaluate('''()=>{const box=document.querySelector('.mark').getBoundingClientRect();return box.top>=0&&box.bottom<innerHeight&&box.width>0}'''),(w,k)
            hit('[data-j="1"]')
            assert page.locator('#val2').input_value()=='120303'
            page.fill('#val2','123')
            assert page.locator('#done').is_disabled()
            page.fill('#val2','720303')
            assert not page.locator('#done').is_disabled()
            hit('[data-do=done]')
            assert page.evaluate("current().status==='checked'")
            hit('#split');hit('[data-act=join]');hit('[data-act=undo]')
            assert page.evaluate("current().status==='checked'&&current().fields[2].value==='720303'")
            hit('[data-view=field]')
            with page.expect_download() as dl:hit('#part')
            with fitz.open(dl.value.path(),filetype='pdf') as pdf:assert len(pdf)==2
            with page.expect_download() as dl:hit('#save')
            saved=json.loads(dl.value.path().read_bytes())
            assert saved['pages'][3]['review']=='split' and saved['mode']=='stored'
            hit('#pick')
            with page.expect_file_chooser() as fc:hit('[data-do=pick]')
            fc.value.set_files(dict(name='case.pdf',mimeType='application/pdf',buffer=make(packet)))
            page.wait_for_selector('.fieldview',timeout=45000)
            assert page.evaluate("docs.length===5&&!info.stored&&!undo&&!Object.keys(reviews).length&&info.pairs.every(p=>p.cnn!==null)")
            assert page.evaluate("!document.body.innerText.replaceAll(' ','').includes('가상바다') && !document.querySelector('.candidates')")
            snap('live')
            hit('[data-act=model]');snap('model')
            assert 'ONNX Runtime Web' in page.locator('#models').inner_text()
            assert '미실행' in page.locator('#models').inner_text()
            hit('#close')
            hit('#split')
            hit('[data-act=hold]')
            assert page.evaluate('!changes("cnn").some(([i])=>i===num)')
            assert not errors
            print('OK',w,h,flush=True)
            page.close()
        browser.close()
if __name__=='__main__':run(*map(Path,sys.argv[1:]))

