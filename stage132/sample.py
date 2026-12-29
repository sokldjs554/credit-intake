from tools.check_browser_reader import *
import sys
root=Path(sys.argv[1])
def serve(r):
 f=root/urlsplit(r.request.url).path[1:]
 if f.is_file():return r.fulfill(path=f)
 r.fulfill(status=404,body='')
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium'))
 for w in (1360,390):
  p=b.new_page(viewport={'width':w,'height':850},is_mobile=w<500,has_touch=w<500)
  p.route('**/*',serve)
  p.on('pageerror',lambda e:print(e))
  p.goto('https://fixture.test/index.html')
  p.wait_for_selector('.fieldview')
  p.click('#pick');p.click('[data-do=sample]')
  p.wait_for_selector('#meter')
  p.wait_for_selector('.work,.error',timeout=240000)
  print(w,p.evaluate("({pages:pages.length,ocr:info?.ocr,boundaries:info?.pairs.length,cnn:info?.pairs.filter(p=>p.cnn!=null).length,elapsed:info?.elapsedMs,docs:docs.map(d=>[d.kind,d.start,d.end])})"))
  assert p.evaluate("info.ocr===15&&info.pairs.length===14&&info.pairs.every(p=>p.cnn!==null)&&docs.length===6")
  p.close()
