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
    page.screenshot(path=args.output/f'{mode}-{width}.jpg',quality=84)
    assert page.locator('.folder').count()==5 and page.locator('.thumb').count()==13
    assert page.locator('.summary .different').all_text_contents()==['3','8']
    assert page.locator('.summary .digits').all_text_contents()==['331207','831207']
    assert page.locator('.evidenceRow').count()==4
    page.wait_for_function('''()=>Array.from(document.querySelectorAll('.strip')).every(c=>{
      const pixels=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
      return pixels.some((v,i)=>i%4===0&&v<140)&&pixels.some(v=>v===255)
    })''')
    for idx,source in enumerate([1,4,5,10]):
        page.locator('.evidenceRow').nth(idx).click()
        page.wait_for_function('''n=>selected.page===n && selected.slot==='기업번호' &&
          el('paper').complete && el('paper').naturalWidth>0 &&
          el('mark').getBoundingClientRect().top>=el('mount').getBoundingClientRect().top-1 &&
          el('mark').getBoundingClientRect().bottom<=Math.min(el('mount').getBoundingClientRect().bottom+1,innerHeight)''',arg=source)
        assert page.input_value('#doc')==str(source)
    page.locator('.evidenceRow').first.click()
    page.click('#plus')
    assert page.inner_text('#scale')=='120%'
    page.click('#scale')
    page.click('#expandPage')
    assert page.locator('#modal img').count()==1
    assert page.is_disabled('#backSheet')
    page.click('#nextSheet')
    assert page.inner_text('#sheetIndex').startswith('2 /')
    page.keyboard.press('ArrowRight')
    page.keyboard.press('ArrowRight')
    assert page.inner_text('#modalTitle')=='사업자등록증'
    page.keyboard.press('ArrowLeft')
    assert page.inner_text('#sheetIndex').startswith('3 /')
    page.click('#closeModal')
    assert page.inner_text('#page').startswith('1 /')
    page.click('#guide')
    assert page.is_hidden('#largePager')
    page.keyboard.press('Escape')
    page.click('[data-tab=split]')
    page.locator('.switches button').last.click()
    assert '2 → 3' in page.inner_text('#split')
    page.locator('.switches button').last.click()
    assert '새 문서 시작' in page.inner_text('#split')
    page.click('[data-tab=log]')
    assert 'DB 1행' in page.inner_text('#trace')
    with page.expect_download() as download:
        page.click('#export')
    record=json.loads(download.value.path().read_text())
    assert record['key']=='H07' and 'pages' not in record and 'token' not in record
    page.locator('.thumb').first.click()
    page.click('#next')
    assert page.inner_text('#page').startswith('2 /')
    page.click('#prev')
    count=0
    for key in ['H07','H03','H06','N01','N05','N08','H02']:
        page.select_option('#case',key)
        loaded(key)
        if key in ['H02','H03','H06']:
            assert page.is_hidden('#compare') and not page.inner_text('#compare')
        if key=='H06':
            assert page.is_visible('#split') and '미확인' in page.inner_text('#split')
            assert not page.locator('#rows button').count()
        if key=='N05':
            assert page.inner_text('.to .digits')=='보류'
            assert '720303' not in page.inner_text('.to .digits')
            assert not page.is_visible('#send')
            assert page.locator('.companies button').count()==2
        if not page.locator('#rows button').count():
            continue
        page.click('[data-tab=fields]')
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
    assert page.locator('.explore option').count()==49
    assert '충청대학교' in page.locator('.explore option:checked').inner_text()
    assert '경계 누락 · 표시 없음' in page.inner_text('.boundary')
    page.locator('.explore select').select_option('0')
    assert '서울장학재단' in page.locator('.explore option:checked').inner_text()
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
        assert '합성 · 직접 분석' in page.inner_text('#meta')
        assert page.is_hidden('#receipt')
        with page.expect_download() as info:page.click('#part')
        assert len(PdfReader(info.value.path()).pages)==3
        page.check('#confirm')
        page.click('#send')
        page.wait_for_selector('#receipt')
        assert 'DB 1행' in page.inner_text('#receipt')
        page.screenshot(path=args.output/f'registered-{width}.jpg',full_page=True)
        page.set_input_files('#file',args.samples/'H06/input.pdf')
        loaded('H06',True)
        assert not page.is_visible('#send') and page.is_hidden('#list') and page.is_hidden('#receipt')
        page.set_input_files('#file',dict(name='outside.pdf',mimeType='application/pdf',buffer=args.external.read_bytes()))
        loaded('external',True)
        assert page.input_value('#case')=='' and page.is_disabled('#analyze')
        assert '외부 · 직접 분석' in page.inner_text('#meta')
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
        assert page.is_enabled('#analyze') and '합성 · 저장 결과' in page.inner_text('#meta')
    assert count==107,count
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
        for offline in [True,False]:
            for width,height in [(1320,1050),(390,844)]:
                page=browser.new_page(viewport=dict(width=width,height=height))
                page.on('pageerror',lambda e:print('ERROR',e,flush=True))
                rows.append(check(page,args,width,offline))
                print(rows[-1],flush=True)
                page.close()
        (args.output/'browser.json').write_text(json.dumps(dict(chromium=browser.version,rows=rows),indent=2)+'\n')
        browser.close()
