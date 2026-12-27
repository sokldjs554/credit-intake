"""Check every packaged WebP and the archived prediction against the exact PDF."""
import base64
import json
import sys
from contextlib import closing
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image
from webapp.server import PRINT, NAMES


def audit(samples, html):
    data = html.read_text(encoding='utf-8').split('window.EXAMPLES=', 1)[1]
    cases, _ = json.JSONDecoder().raw_decode(data)
    assert set(cases) == set(NAMES)
    pages = fields = 0
    for key, case in cases.items():
        pdf = (samples / key / 'input.pdf').read_bytes()
        assert case['edition'] == 123 and not case['live']
        result = case['result']
        assert result == json.loads((PRINT / f'{key}.json').read_text(encoding='utf-8'))
        assert result['sha256'] == sha256(pdf).hexdigest()
        fields += sum(len(d['rows']) for d in result['docs'])
        with closing(pdfium.PdfDocument(pdf)) as src:
            assert len(src) == len(case['pages'])
            for i, uri in enumerate(case['pages']):
                raw = base64.b64decode(uri.split(',', 1)[1], validate=True)
                with Image.open(BytesIO(raw)) as web:
                    assert web.size == (1008, 1410) and web.format == 'WEBP'
                    with closing(src[i]) as page, closing(page.render(scale=3)) as bitmap:
                        assert web.convert('RGB').tobytes() == bitmap.to_pil().convert('RGB').tobytes()
                pages += 1
    assert pages == 93 and fields == 107
    return dict(packets=len(cases), matched_pages=pages, matched_fields=fields,
                html_sha256=sha256(html.read_bytes()).hexdigest())


if __name__ == '__main__':
    print(json.dumps(audit(*map(Path, sys.argv[1:]))))
