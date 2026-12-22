from playwright.sync_api import sync_playwright
import json
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 out=[]
 for x,y in [(1440,1000),(390,844)]:
  t=b.new_page(viewport={'width':x,'height':y})
  t.goto('http://127.0.0.1:8851')
  t.wait_for_selector('#rows button')
  t.locator('#analyze').click()
  t.locator("#detail").filter(has_text="합성 CNN").wait_for(timeout=35000)
  # Review evidence is rendered by the local app. No image is exported.
  z=t.locator('#detail').inner_text()
  assert '일치' in z
  overflow=t.evaluate('document.documentElement.scrollWidth-window.innerWidth')
  t.locator('#case').select_option('H06')
  t.locator("#content").wait_for()
  assert "합성 CNN" not in t.locator("#detail").inner_text()
  out.append(dict(viewport=[x,y],overflow=overflow,fresh_agreement=True,cleared=True))
 print(json.dumps(out,indent=2))
 b.close()
