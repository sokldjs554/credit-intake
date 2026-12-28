"""Exercise the synthetic-doc links and their OCR boxes without network access."""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright


def test_width(page, width, height, shots):
    page.set_viewport_size(dict(width=width, height=height))

    def press(action):
        page.locator(f'[data-act="{action}"]:visible').first.click()

    for slug, n, count in [('application',1,5), ('business',6,3), ('tax',11,2), ('closing',7,3), ('statement',12,4)]:
        page.evaluate("slug=>location.hash=slug", slug)
        page.wait_for_function("n=>pg===n && reading", arg=n)
        page.evaluate("document.fonts.ready")
        page.evaluate("document.querySelector('.sheet img').decode()")
        assert page.locator('.facts .cite').count() == count
        if shots and width in (390,1320):
            page.screenshot(path=shots / f'{width}-{slug}.jpg', quality=92)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        for slot in page.evaluate("findDoc(pg).rows.map(r=>r.slot)"):
            press(f'cite:{n}:{slot}')
            assert page.evaluate("field") == slot
            assert page.evaluate("""()=>{
                const b=document.querySelector('.canvas').getBoundingClientRect();
                const r=document.querySelector('.sheet .marker').getBoundingClientRect();
                return r.x>=b.x-1 && r.right<=b.right+1 && r.y>=Math.max(b.y,0)-1
                       && r.bottom<=Math.min(b.bottom,innerHeight)+1;
            }"""), (n, width, slot)
        if n == 1:
            for other in [2, 3]:
                page.locator(f'.ledgerTab[data-act="sheet:{other}"]').click()
                assert page.evaluate("pg") == other
                assert page.locator('.facts .cite').count() == 0
            page.locator('.coverView [data-act="cover:1"]').click()
        if n == 12:
            page.locator('.ledgerTab[data-act="sheet:13"]').click()
            assert '4,292,000 + 1,620,200 = 5,912,200원' in page.locator('.reconciliation').inner_text()
            assert page.locator('.bank .posting').count()==10
            page.wait_for_function("document.querySelector('.sheet img').complete")
            if shots and width in (390,1320):
                page.screenshot(path=shots / f'{width}-account.jpg', quality=92)
            press('number:1:0')
            assert '5,912,200 − 632,500 = 5,279,700원' in page.locator('.reconciliation').inner_text()
            press('cover:12')
            assert page.evaluate("pg===12 && field==='예금주'")
        if n == 7:
            page.locator('.ledgerTab[data-act="sheet:8"]').click()
            assert '36,014' in page.locator('.calc').inner_text()
        press('return')
        assert page.evaluate('!reading && pg===4')
    press('view:gallery')
    press('cover:4')
    assert page.locator('.facts [data-act="cite:4:상호"]').inner_text().strip() == '가상 바다'
    press('cases')
    press('case:H06')
    assert page.evaluate("!reading && data.key==='H06' && !document.querySelector('.coverView')")
    press('cases')
    press('case:H02')
    print('OK',width,flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('html', type=Path)
    parser.add_argument('--shots', type=Path)
    args = parser.parse_args()
    errors = []
    with sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=shutil.which('chromium'),headless=True)
        page = browser.new_page()
        page.set_default_timeout(8000)
        page.context.set_offline(True)
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.evaluate("location.hash='application'")
        page.set_content(args.html.read_text(encoding='utf-8'))
        for w,h in ((1320,900),(390,844),(320,640),(768,1024),(1024,768),(1440,900)):
            test_width(page,w,h,args.shots)
        assert not errors, errors
        browser.close()


if __name__ == '__main__':
    main()
