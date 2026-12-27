"""Exercise a running local review service and the offline export in Chromium."""
import argparse,json,shutil
from pathlib import Path
from io import BytesIO
from playwright.sync_api import sync_playwright
from pypdf import PdfReader,PdfWriter


def check(page,args,width,offline):
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.set_default_timeout(30000)
    if offline:
        page.context.set_offline(True)
        page.set_content(args.offline.read_text())
    else:
        page.goto(args.url)
    page.wait_for_selector('#content')
    def fits():
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    def loaded(k,live=False):
        page.wait_for_function("""([k,live])=>!busy && data?.key===k && data.live===live
            && document.querySelector('#paper').naturalWidth>0""",arg=[k,live])
        fits()
    loaded('H07')
    assert '331207' in page.inner_text('#pair') and '831207' in page.inner_text('#pair')
    assert page.is_visible('#upload')!=offline
    mode='stored' if offline else 'local'
    page.screenshot(path=args.output/f'{mode}-{width}.png')
    assert page.locator('#readings .different').all_text_contents()==['3','8']
    assert page.locator('#readings .digits').all_text_contents()==['331207','831207']
    assert page.locator('#readings .origin').count()==2
    assert page.evaluate("""() => Array.from(document.querySelectorAll('.origin')).every(b=>{
        const c=b.querySelector('canvas'), ctx=c.getContext('2d');
        return c.getBoundingClientRect().width*.55 <= b.clientWidth &&
            c.getBoundingClientRect().bottom<=innerHeight &&
            ctx.getImageData(320,0,180,c.height).data.some(v=>v<140)
    })""")
    page.click('#allProof')
    assert page.is_visible('#proofs') and page.locator('.evidenceRow').count()==4
    fits()
    page.screenshot(path=args.output/f'proof-{mode}-{width}.png')
    for idx,source in enumerate([1,4,5,10]):
        page.locator('.evidenceRow').nth(idx).click()
        assert page.input_value('#doc')==str(source)
        assert page.evaluate("""n=>selected.page===n && selected.slot==='기업번호' &&
            el('crop').getBoundingClientRect().bottom<=innerHeight &&
            el('crop').getBoundingClientRect().top>=0""",source)
    page.click('#allProof')
    assert page.is_hidden('#proofs')
    page.click('#readings .B .origin')
    assert page.input_value('#doc')=='1'
    page.click('#next')
    assert page.inner_text('#page').startswith('2 /')
    page.click('#prev')
    count=0
    for key in ['H07','H03','H06','N01','N05','N08','H02']:
        page.select_option('#case',key)
        loaded(key)
        assert not page.is_visible('#proofs')
        if key in ['H02','H03','H06']:
            assert page.is_hidden('#comparison') and not page.inner_text('#readings')
        if key=='N05':
            assert page.inner_text('.B .digits')=='보류'
            assert '720303' not in page.inner_text('.B .digits')
            assert not page.is_visible('#send')
        for value in page.locator('#doc option').evaluate_all('opts=>opts.map(o=>o.value)'):
            page.select_option('#doc',value)
            page.wait_for_function('document.querySelector("#paper").naturalWidth>0')
            for idx in range(page.locator('#rows button').count()):
                page.locator('#rows button').nth(idx).click()
                assert page.evaluate("""()=> {
                  const box=el('crop').getBoundingClientRect(), row=selected;
                  const image=el('paper').getBoundingClientRect(), m=el('mark').getBoundingClientRect();
                  return row.page===pg && box.top>=0 && box.bottom<=innerHeight &&
                   Math.abs((m.top-image.top)/image.height-row.value_box[1]/1410)<.001 &&
                   el('crop').getContext('2d').getImageData(0,0,el('crop').width,el('crop').height).data.some(v=>v<150)
                }""")
                count+=1
    page.click('#labTab')
    fits()
    page.click('#deskTab')
    if not offline:
        page.click('#analyze')
        assert page.is_visible('#progress') and not page.is_visible('#content')
        loaded('H02',True)
        assert page.is_disabled('#isolate')
        page.fill('#note','등록증과 상호 불일치')
        page.click('#isolate')
        page.wait_for_selector('#confirm')
        assert 'v2' in page.inner_text('#meta') and page.input_value('#doc')=='1'
        assert page.is_disabled('#send')
        page.check('#confirm')
        page.click('#send')
        page.wait_for_selector('#receipt')
        assert 'DB 1행' in page.inner_text('#receipt')
        page.set_input_files('#file',args.samples/'H07/input.pdf')
        loaded('H07',True)
        assert page.is_hidden('#receipt')
        with page.expect_download() as info:page.click('#part')
        assert len(PdfReader(info.value.path()).pages)==3
        page.check('#confirm')
        page.click('#send')
        page.wait_for_selector('#receipt')
        assert 'DB 1행' in page.inner_text('#receipt')
        page.screenshot(path=args.output/f'registered-{width}.png',full_page=True)
        page.set_input_files('#file',args.samples/'H06/input.pdf')
        loaded('H06',True)
        assert not page.is_visible('#send') and page.is_hidden('#list') and page.is_hidden('#receipt')
        page.set_input_files('#file',dict(name='outside.pdf',mimeType='application/pdf',buffer=args.external.read_bytes()))
        loaded('external',True)
        assert page.is_hidden('#part') and not page.is_visible('#send') and page.is_hidden('#list')
        def reject(raw):
            page.set_input_files('#file',dict(name='bad.pdf',mimeType='application/pdf',buffer=raw))
            page.wait_for_selector('#progress:not(.working)')
            assert page.is_hidden('#content') and 'PDF' in page.inner_text('#progress')
        reject(b'bad input')
        writer=PdfWriter()
        for _ in range(21):writer.add_blank_page(200,300)
        buf=BytesIO()
        writer.write(buf)
        reject(buf.getvalue())
        page.select_option('#case','H07')
        loaded('H07')
    assert not errors,errors
    return dict(width=width,offline=offline,evidence_clicks=4,field_clicks=count,page_errors=errors,
                live=[] if offline else ['H02 isolation v2 + register','H07 upload + export + register',
                                          'H06 blocked','external blocked','bad file','21 pages','reset'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('url')
    for k in ['samples','offline','external','output']:p.add_argument(k,type=Path)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    rows=[]
    with sync_playwright() as driver:
        browser=driver.chromium.launch(executable_path=shutil.which('chromium'),headless=True)
        for offline in [False,True]:
            for width,height in [(1320,1050),(390,844)]:
                page=browser.new_page(viewport=dict(width=width,height=height))
                page.on('pageerror',lambda e:print('ERROR',e,flush=True))
                rows.append(check(page,args,width,offline))
                print(rows[-1],flush=True)
                page.close()
        (args.output/'browser.json').write_text(json.dumps(dict(chromium=browser.version,rows=rows),indent=2)+'\n')
        browser.close()
