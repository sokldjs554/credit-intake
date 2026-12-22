"""Install two audited, pinned Windows wheels before any source document is opened."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
from io import BytesIO
import os, platform, sys, time, tempfile

ROOT=Path(__file__).resolve().parents[1]
TARGET=Path.home()/'credit42-pdf-v1'
PACKAGES=(
 ('55/e9/2f1b344edee308b41c88c70cf14556985dd2796b04cfd7e7ac5ecd2c2ca8/tesserocr-2.13.0-cp311-cp311-win_amd64.whl',
  'cdc10143bb3b7189fea969033ac248c87129b88201f19f33f67b12c167a1cfed'),
 ('a4/f3/8d3a350efb4286b5ebdabcf6736f51d8e3b10dbe68804c6930b00f5cf329/pypdfium2-4.30.1-py3-none-win_amd64.whl',
  '598a7f20264ab5113853cba6d86c4566e4356cad037d7d1f849c8c9021007e05'))
def verify():
    for line in (ROOT/'SHA256SUMS').read_text('utf8').splitlines():
        digest,name=line.split('  ',1)
        if sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('kit integrity')

def obtain(route,digest):
    local=ROOT/route.split('/')[-1]
    if local.exists():
        data=local.read_bytes()
    else:
        for attempt in range(3):
            print('PyPI',local.name,attempt+1,flush=True)
            try:
                with urlopen('https://files.pythonhosted.org/packages/'+route,timeout=45) as r:
                    data=r.read(30_000_000)
                break
            except OSError:
                if attempt==2:raise
                time.sleep(2)
    if sha256(data).hexdigest()!=digest:raise ValueError('wheel integrity')
    return data

def setup():
    try:verify()
    except OSError:raise ValueError("kit integrity") from None
    if sys.version_info[:2]!=(3,11) or sys.platform!='win32' or sys.maxsize<2**32 or platform.machine().lower() not in ('amd64','x86_64'):
        raise RuntimeError('need Windows x64 CPython 3.11')
    if not TARGET.exists():
        with tempfile.TemporaryDirectory(dir=TARGET.parent) as tmp:
            dest=Path(tmp)/'lib'
            for route,digest in PACKAGES:
                with ZipFile(BytesIO(obtain(route,digest))) as wheel:
                    if any(not (dest/n).resolve().is_relative_to(dest.resolve()) for n in wheel.namelist()):
                        raise ValueError('wheel path')
                    wheel.extractall(dest)
            dest.rename(TARGET)
    sys.path.insert(0,str(TARGET))
    import tesserocr,pypdfium2
    os.chdir(ROOT)
    with tesserocr.PyTessBaseAPI(path='pdf42/',lang='kor',psm=7):pass
    print('PDF ready',tesserocr.tesseract_version().splitlines()[0])

if __name__=='__main__':
    try:setup()
    except Exception as exc:
        print('Setup failed',type(exc).__name__)
        if isinstance(exc,(ValueError,RuntimeError)) and str(exc) in (
            'kit integrity','wheel integrity','wheel path','need Windows x64 CPython 3.11'):
            print(str(exc))
            sys.exit(2)
        sys.exit(1)
