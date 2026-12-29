from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import urlsplit
import shutil,zipfile,sys,tempfile
with zipfile.ZipFile(sys.argv[1]) as z:
 temp=tempfile.TemporaryDirectory()
 z.extractall(temp.name)
root=Path(temp.name)/'credit-review/demo'
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'))
 for w,h in [(320,700),(390,844),(768,960),(1024,768),(1360,850)]:
  p=b.new_page(viewport=dict(width=w,height=h),is_mobile=w<820,has_touch=w<820)
  p.route('**/*',lambda r:r.fulfill(path=root/urlsplit(r.request.url).path[1:]))
  p.goto('https://fixture.test/index.html')
  p.wait_for_selector('.conflict')
  p.evaluate('document.fonts.ready')
  if w in [390,1360] and len(sys.argv)>2:p.screenshot(path=Path(sys.argv[2])/f'credit-review-{w}.jpg',quality=94)
  for k in ['기업번호','상호','대표자','신청일','신청금액']:
   loc=p.locator('[aria-label="'+k+' 원문"]')
   if w<820:loc.tap()
   else:loc.click()
   p.wait_for_timeout(100)
   assert p.evaluate('''()=>{const m=document.querySelector('#canvas .mark').getBoundingClientRect(),v=document.querySelector('#canvas').getBoundingClientRect();return m.left>=v.left-1&&m.right<=v.right+1&&m.top>=v.top-1&&m.bottom<=v.bottom+1&&m.bottom<=innerHeight&&m.top>=0}'''),(w,k)
  print(w,'all 5 evidence marks fully visible',flush=True)
  p.close()
temp.cleanup()
