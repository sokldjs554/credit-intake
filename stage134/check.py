"""Unpack the portable artifact, start the loopback server and verify a full upload."""
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from tools.check_browser_reader import make, packet
from playwright.sync_api import sync_playwright


def check(archive):
    with tempfile.TemporaryDirectory() as folder:
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            z.extractall(folder)
        root = Path(folder) / 'credit-review'
        server = subprocess.Popen([sys.executable, 'start.py'], cwd=root, stdout=subprocess.PIPE,
                                  env=dict(os.environ, BROWSER='true'))
        try:
            url = server.stdout.readline().decode().strip()
            assert url.startswith('http://127.0.0.1:')
            with urllib.request.urlopen(url+'ai/credit-local.zip',timeout=20) as response:
                with zipfile.ZipFile(io.BytesIO(response.read())) as kit:
                    assert kit.testzip() is None
                    for name in ('workspace.js', 'models.js', 'reader.js', 'reader.css', 'review.html'):
                        assert kit.read('ui/'+name) == (root/'demo'/name).read_bytes()
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
                page = browser.new_page(viewport={'width':1360, 'height':850})
                errors = []
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.on('request',lambda r:errors.append(r.url) if r.url.startswith('http') and
                        (not r.url.startswith(url) or r.method!='GET') else None)
                page.goto(url)
                page.wait_for_selector('.conflict')
                assert page.locator('#val2').input_value()==''
                page.set_input_files('#file',dict(name='packet.pdf',mimeType='application/pdf',
                                                   buffer=make(packet,scan=[4])))
                page.wait_for_selector('.origin:text-is("직접 분석")',timeout=120000)
                assert page.evaluate('docs.length===5 && info.ocr===1 && info.pairs.every(p=>p.cnn!==null)')
                assert not errors, errors
                print('ZIP OK | loopback OK | nested kit OK | 6 pages, 1 scan, 5 CNN results, 5 documents | external requests 0')
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == '__main__':
    check(sys.argv[1])
