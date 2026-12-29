"""Run the generated browser reader against synthetic PDF files without external I/O."""
import argparse
import json
import shutil
from pathlib import Path
from urllib.parse import urlsplit
import fitz
from playwright.sync_api import sync_playwright


def make(pages, scan=(), password=False):
    doc=fitz.open()
    for i,lines in enumerate(pages):
        p=doc.new_page()
        for j,line in enumerate(lines):
            p.insert_text((40,82+j*55),line,fontname='korea',fontsize=23 if not j else 17)
        if i in scan:
            pix=p.get_pixmap(matrix=fitz.Matrix(1.8,1.8))
            doc.delete_page(i)
            p=doc.new_page()
            p.insert_image(p.rect,pixmap=pix)
    opts=dict(encryption=fitz.PDF_ENCRYPT_AES_256,owner_pw='fixture',user_pw='fixture') if password else {}
    return doc.tobytes(deflate=True,**opts)


packet=[
 ['기업 여신 신청서','상호 : 해봄기계','대표자 : 김미래','신청금액 : 47,900,000원','신청일 : 2026-01-05'],
 ['자금 사용 계획서','원자재 매입 및 생산 설비 확충'],
 ['사업자등록증','상호 : 해봄기계','대표자 : 김미래','사업자등록번호 : 000-00-00000','개업일 : 2017-05-06'],
 ['재무제표','회사명 : 해봄기계','매출액 : 920,000천원','결산일 : 2025-12-31'],
 ['납세증명서','상호 : 해봄기계','발급일 : 2025-12-01','만료일 : 2025-12-31'],
 ['거래내역서','예금주 : 해봄기계','조회기간 : 2025-11-01 ~ 2025-11-30','최종잔액 : 6,700,000원']]


def check(page, width, path):
    def click(key):page.locator('[data-do='+key+']').first.click()
    def upload(payload, ok=True):
        page.locator('#file').set_input_files(dict(name='unseen.pdf',mimeType='application/pdf',buffer=payload))
        page.wait_for_selector('.work' if ok else '.error',timeout=120000)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.on('dialog',lambda dialog:dialog.accept())
    page.set_viewport_size(dict(width=width,height=850))
    page.goto('https://fixture.test/examples.html')
    page.wait_for_selector('#analyzeLink')
    page.wait_for_selector('.desk')
    assert page.evaluate("""() => {
      const r = document.querySelector('#analyzeLink').getBoundingClientRect()
      return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2).id==='analyzeLink' && document.documentElement.scrollWidth<=innerWidth
    }""")
    page.click('#analyzeLink')
    page.wait_for_selector('#drop')
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    upload(make(packet))
    summary=page.evaluate('docs.map(d=>[d.kind,d.start,d.end])')
    assert summary==[[0,0,1],[1,2,2],[2,3,3],[3,4,4],[4,5,5]],summary
    page.click('[data-view=groups]')
    page.locator('.sheets .sheet').first.click()
    assert '47,900,000원' in page.evaluate('current().fields.map(f=>f.value)')
    assert page.evaluate("flags(docs[3],docs).includes('신청일 이전 만료')")
    assert page.evaluate("docs[4].fields[1].value==='2025-11-01'")
    page.locator('[aria-label="신청금액 원문"]').click()
    assert page.evaluate("""()=>{const m=document.querySelector('.mark').getBoundingClientRect(),b=document.querySelector('#canvas').getBoundingClientRect();return m.top>=b.top-1&&m.bottom<=b.bottom+1&&m.bottom<=innerHeight}""")
    click('next')
    page.click('#split')
    page.click('.decisions [data-act=split]')
    page.click('[data-view=field]')
    assert page.evaluate('docs.length')==6
    page.select_option('#type','0')
    assert page.evaluate('current().kind')==0
    page.click('#split')
    page.click('.decisions [data-act=join]')
    page.click('[data-view=field]')
    assert page.evaluate('docs.length')==5
    with page.expect_download() as dl:click('pdf')
    assert len(fitz.open(dl.value.path(),filetype='pdf'))==2
    click('prev')
    page.fill('#val0','직접수정')
    click('done')
    assert page.evaluate("current().status==='checked'")
    page.click('[data-view=groups]')
    page.locator('.groupcap button').nth(1).click()
    click('hold')
    with page.expect_download() as dl:page.click('#save')
    result=json.loads(dl.value.path().read_text())
    assert result['documents'][0]['fields'][0]['edited']
    assert result['documents'][1]['status']=='hold'
    upload(make([['여신신청서','신청금액 : 1,000원','신청금액 : 2,000원']]))
    assert not page.locator('#val4').input_value()
    assert '값 충돌' in page.locator('#issues').inner_text()
    assert '직접수정' not in page.content()
    upload(make([[]]))
    assert page.evaluate('current().kind===5 && current().fields.length===0')
    for payload in [b'broken',make([[]]*21),make([['비공개']],password=True)]:
        upload(payload,False)
        assert page.evaluate('!pages.length&&!docs.length')
    click('sample')
    page.wait_for_selector('#meter')
    click('cancel')
    page.wait_for_selector('#drop')
    upload(make([packet[0],packet[4]],scan=[1]))
    mixed=page.evaluate('({ocr:info.ocr, types:docs.map(d=>d.kind),fields:docs.map(d=>d.fields.map(f=>f.value))})')
    assert mixed['ocr']==1 and len(mixed['types'])==2,mixed
    page.click('#menu')
    page.click('#reset')
    assert page.evaluate('!pages.length&&!docs.length')
    return dict(width=width,textPacket=summary,mixed=mixed)


def run(root,output):
    def serve(route):
        req=route.request
        url=urlsplit(req.url)
        if url.netloc!='fixture.test' or req.method!='GET':
            blocked.append(url.netloc)
            return route.abort()
        path=root/url.path.lstrip('/')
        if path.is_file():return route.fulfill(path=path)
        return route.fulfill(status=404,body='')
    blocked,errors,rows=[],[],[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for width in [1320,390,320,900]:
            page=browser.new_page(is_mobile=width<600,has_touch=width<600)
            page.on('pageerror',lambda err:(print('ERROR',err),errors.append(str(err))))
            page.set_default_timeout(5500)
            page.route('**/*',serve)
            rows.append(check(page,width,root))
            print(rows[-1],flush=True)
            page.close()
        assert not errors and not blocked,(errors,blocked)
        output.write_text(json.dumps(dict(rows=rows,errors=errors,blocked=blocked,chromium=browser.version),ensure_ascii=False,indent=2)+'\n')
        browser.close()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    run(args.root,args.output)
