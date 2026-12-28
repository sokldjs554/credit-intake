"""Exercise a running local review service and the offline export in Chromium."""
import argparse,json,shutil
from pathlib import Path
from io import BytesIO
from playwright.sync_api import sync_playwright
from pypdf import PdfReader,PdfWriter


def check(page,args,width,offline):
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.set_default_timeout(16000 if offline else 60000)
    if offline:
        page.context.set_offline(True)
        page.set_content(args.offline.read_text())
    else:
        page.goto(args.url)
    def press(act):
        page.locator('[data-act="'+act+'"]:visible').first.click()

    def loaded(key,live=False):
        page.wait_for_function('([k,v])=>!busy && data?.key===k && data.live===v',arg=[key,live])
        page.evaluate('document.fonts.ready')
        page.evaluate('Promise.all(Array.from(document.images, im=>im.decode()))')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),key

    mode='stored' if offline else 'local'
    loaded('H02')
    page.screenshot(path=args.output/f'{mode}-{width}.jpg',quality=90)
    assert page.locator('.diff .cite').all_text_contents()==['가상 바다','가상 누리','박지훈','이서윤']
    assert page.locator('.hold .cite').first.inner_text()=='판독 보류'
    for n in (6,4):
        for target in ['기업번호','대표자','상호']:
            press(f'cite:{n}:{target}')
            loaded('H02')
            assert page.evaluate('[pg,field]')==[n,target]
            assert page.evaluate("""()=>{
                const b=document.querySelector('.canvas').getBoundingClientRect(),r=document.querySelector('.sheet .marker').getBoundingClientRect();
                return r.y>=Math.max(0,b.y)-1 && r.bottom<=Math.min(b.bottom,innerHeight)+1 && r.x>=b.x-1 && r.right<=b.right+1
            }"""),target
    if width<=870:
        page.evaluate('window.scrollTo(0,document.body.scrollHeight)')
        press('cite:6:상호')
        assert page.locator('.sheet .marker').bounding_box()['y']>=0
        press('cite:4:상호')
    page.keyboard.press('ArrowLeft')
    assert page.evaluate('pg===3')
    page.keyboard.press('ArrowRight')
    assert page.evaluate('pg===4')
    press('flip:1')
    assert page.evaluate('pg')==5 and not page.locator('.sheet .marker').count()
    press('flip:-1')
    assert page.evaluate('pg')==4
    if width>870:
        press('sheet:6')
        assert page.evaluate("pg===6 && field==='상호'")
        press('sheet:4')
    press('open:4')
    assert '가상 바다' in page.inner_text('#inside')
    press('zoom:25')
    assert page.inner_text('#scale')=='125%'
    page.keyboard.press('ArrowRight')
    assert page.inner_text('.tools b:first-of-type')=='5 / 15'
    page.keyboard.press('Escape')
    for page_no,expected in [('1','needs_review'),('4','ready')]:
        press('choose:'+page_no)
        assert page.evaluate('choice===pg && pg==='+page_no)
        if page_no=='1':assert 'A를 분리하면' in page.inner_text('.lead')
        press('separate')
        page.wait_for_selector('[data-act=reset]')
        assert page.evaluate('data.result.adapted.state')==expected
        press('view:log')
        assert '전송' in page.inner_text('.log')
        press('view:review')
        press('reset')
    with page.expect_download() as dl:
        press('view:log')
        page.locator('.intro [data-act=save]').click()
    record=json.loads(dl.value.path().read_text())
    assert record['key']=='H02' and 'token' not in record and 'pages' not in record
    for _ in range(2):
        press('more')
        press('lab')
        assert page.locator('.explore option').count()==49
        page.keyboard.press('Escape')
    count=pages=0
    for k in ['H07','H03','H06','N01','N05','N08','H02']:
        press('cases')
        press('case:'+k)
        loaded(k)
        assert not page.locator('[data-act=reset]').count()
        if k=='N05':assert '가상 바다' in page.inner_text('.lead')
        if k=='H06':assert '가려' in page.inner_text('#scene') or '6쪽' in page.inner_text('#scene')
        if k!='H02':
            assert page.evaluate("""()=>{const b=document.querySelector('.canvas').getBoundingClientRect();
              const m=document.querySelector('.marker').getBoundingClientRect();
              return m.top>=b.top-1&&m.bottom<=b.bottom+1}"""),k
        press('view:gallery')
        loaded(k)
        pages+=page.locator('.leaf').count()
        for n in page.evaluate('data.result.docs.map(d=>d.range.first)'):
            press('open:'+str(n))
            for j in range(page.locator('.infoPane .lineItem').count()):
                press('row:'+str(j))
                page.wait_for_function("""()=>{
                  const b=el('viewport').getBoundingClientRect(),m=el('zoomed').querySelector('.marker').getBoundingClientRect();
                  return el('zoomed').querySelector('img').naturalWidth && m.top>=b.top-2 && m.bottom<=b.bottom+2
                }""")
                count+=1
            page.keyboard.press('Escape')
    assert count==107 and pages==93
    if not offline:
        press('more')
        press('live')
        loaded('H02',True)
        press('separate')
        page.wait_for_selector('[data-act=reset]')
        press('view:log')
        page.check('#confirm')
        press('register')
        page.wait_for_selector('.log p')
        assert 'DB 1행' in page.inner_text('.log')
        page.set_input_files('#file',args.samples/'H07/input.pdf')
        loaded('H07',True)
        press('view:gallery')
        with page.expect_download() as part:
            press('part:1')
        assert len(PdfReader(part.value.path()).pages)==3
        page.set_input_files('#file',args.samples/'H06/input.pdf')
        loaded('H06',True)
        press('view:log')
        assert '전송 차단' in page.inner_text('.log')
        page.set_input_files('#file',dict(name='external.pdf',mimeType='application/pdf',buffer=args.external.read_bytes()))
        loaded('external',True)
        assert not page.locator('#send').count()
        writer=PdfWriter()
        for _ in range(21):writer.add_blank_page(200,300)
        buf=BytesIO()
        writer.write(buf)
        for raw in (b'bad input',buf.getvalue()):
            page.set_input_files('#file',dict(name='bad.pdf',mimeType='application/pdf',buffer=raw))
            page.wait_for_selector('#loading:not(.busy)')
            assert not page.inner_text('#scene') and not page.evaluate('!!data')
        press('cases')
        press('case:H02')
        loaded('H02')
    assert not errors,errors
    return dict(width=width,offline=offline,pages=pages,fields=count,page_errors=errors)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('url')
    for k in ['samples','offline','external','output']:p.add_argument(k,type=Path)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    rows=[]
    with sync_playwright() as driver:
        browser=driver.chromium.launch(executable_path=shutil.which('chromium'),headless=True)
        for offline in [True,False]:
            for width,height in [(1320,900),(390,844)]:
                page=browser.new_page(viewport=dict(width=width,height=height))
                page.on('pageerror',lambda e:print('ERROR',e,flush=True))
                rows.append(check(page,args,width,offline))
                print(rows[-1],flush=True)
                page.close()
        (args.output/'browser.json').write_text(json.dumps(dict(chromium=browser.version,rows=rows),indent=2)+'\n')
        browser.close()
