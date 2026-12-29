"""Build a portable version of the review app from the private v10 static assets."""
from pathlib import Path
import json
import sys
import zipfile

HERE = Path(__file__).resolve().parent
APP = HERE.parent / 'webapp'


def build(dist, out):
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as archive:
        def add(name, data):
            archive.writestr('credit-review/' + name, data)

        for f in sorted(dist.rglob('*')):
            if not f.is_file() or f.name in {'credit-packet.zip','credit-local.zip','credit-check.zip'}:
                continue
            name = f.relative_to(dist).as_posix()
            source = APP / ('review.html' if name == 'index.html' else name)
            add('demo/' + name, (source if source.is_file() else f).read_bytes())
        with zipfile.ZipFile(dist / 'ai/credit-local.zip') as pc:
            add('kit.json', json.dumps(pc.namelist()))
            for name in pc.namelist():
                if not name.startswith('ui/'):
                    src = HERE.parent / 'stage130' / 'START.md'
                    add('kit/' + name, src.read_bytes() if name == 'START.md' else pc.read(name))
        for name in ['start.py', 'START.md']:
            add(name, (HERE / name).read_bytes())
        add('START.cmd', '@echo off\r\ncd /d "%~dp0"\r\nwhere py >nul 2>nul && (py -3 start.py) || (python start.py)\r\npause\r\n')
        add('START.command', '#!/bin/sh\ncd "$(dirname "$0")" || exit 1\nexec python3 start.py\n')
        archive.getinfo('credit-review/START.command').external_attr = 0o100755 << 16
    with zipfile.ZipFile(out) as archive:
        assert archive.testzip() is None
        print(len(archive.namelist()), out.stat().st_size)


if __name__ == '__main__':
    build(*map(Path, sys.argv[1:]))
