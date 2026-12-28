"""Check the statement, ledger and source links in the packaged offline demo."""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright


def verify(page, width, height):
    def press(action):
        page.locator(f'[data-act="{action}"]:visible').first.click()

    page.set_viewport_size({'width': width, 'height': height})
    press('view:gallery')
    press('open:8')
    press('number:6:1')
    assert page.locator('.numCell[aria-pressed=true]').inner_text() == '30,514'
    assert '30,514 = 12,700 + 17,814' in page.locator('.calc').inner_text()
    for n in (8, 9, 10, 13, 14, 15):
        if n == 13:
            press('view:gallery')
            press('open:13')
        elif n != 8:
            page.locator(f'.ledgerTab[data-act="sheet:{n}"]').click()
        page.evaluate('document.fonts.ready')
        page.evaluate("document.querySelector('.sheet img').decode()")
        assert page.evaluate("pg") == n
        assert page.evaluate("""()=>{
          const panel=document.querySelector('.panel');
          return document.documentElement.scrollWidth<=innerWidth && panel.scrollWidth<=panel.clientWidth;
        }"""), (width, n)
        if n >= 13:
            assert page.evaluate('''()=>{
              const t=statement(pg), copy=structuredClone(t);
              copy.rows[2][2].value+=1;
              if(!reconcile(copy,2).includes('확인 필요'))return false;
              copy.opening.value=null;
              if(!reconcile(copy,0).includes('확인 필요'))return false;
              copy.rows[1].find(c=>!c.dash).value=null;
              if(!reconcile(copy,1).includes('확인 필요'))return false;
              return t.rows.every((_,i)=>reconcile(t,i).includes('잔액 일치'));
            }'''), (width, n)
        last = page.locator('.accountGrid tbody tr').count() - 1
        for i, j in [(0, 0), (1, 1), (last, 1)]:
            press(f'number:{i}:{j}')
            page.wait_for_function("""()=>{
              const b=document.querySelector('.canvas').getBoundingClientRect();
              const r=document.querySelector('.sheet .marker').getBoundingClientRect();
              return r.x>=b.x-1 && r.right<=b.right+1 && r.y>=Math.max(b.y,0)-1
                  && r.bottom<=Math.min(b.bottom,innerHeight)+1;
            }""")
        press(f'open:{n}')
        press(f'goto:{n}')
        assert page.evaluate('!el("popup").open')
    press('return')
    assert page.evaluate("pg===4 && !document.querySelector('.ledgerView')")
    print('OK', width, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('html', type=Path)
    args = parser.parse_args()
    errors = []
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=shutil.which('chromium'), headless=True)
        page = browser.new_page()
        page.set_default_timeout(7000)
        page.context.set_offline(True)
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.evaluate("location.hash='financial'")
        page.set_content(args.html.read_text(encoding='utf-8'))
        page.wait_for_selector('.ledgerView')
        assert page.evaluate('pg===8')
        for w, h in [(1340, 900), (390, 844), (320, 640), (768, 1024), (1024, 768), (1440, 900)]:
            verify(page, w, h)
        page.evaluate("location.hash='account'")
        page.wait_for_selector('.bank')
        assert page.evaluate('pg===13')
        assert not errors, errors
        browser.close()


if __name__ == '__main__':
    main()
