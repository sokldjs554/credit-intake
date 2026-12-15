"""Standalone comparison of frozen receipt pairs and stored OCR, no network."""
import base64
from io import BytesIO
from pathlib import Path
import sys
import json
from hashlib import sha256
from tools.company_trial import OUT, ROOT, render


def picture(d, side, mode):
    img, _ = render(d, side, mode)
    assert sha256(img.tobytes()).hexdigest() == d['images'][side+'_'+mode]
    buf = BytesIO()
    img.save(buf, 'PNG')
    return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()


def build(dest):
    raw = (OUT/'manifest.json').read_bytes()
    results = json.loads((OUT/'results.json').read_text())
    assert results['manifest_sha256'] == sha256(raw).hexdigest()
    data = {}
    for i, d in enumerate(json.loads(raw)['docs']):
        key = d['key']
        data[key] = dict(doc=d, app=picture(d, 'application', 'clean'))
        for mode in ['clean', 'blur']:
            row = results['modes'][mode]['rows'][i]
            assert row['key'] == key
            data[key][mode] = dict(row=row, reg=picture(d, 'registration', mode))
    page = (ROOT/'templates/company_report.html').read_text()
    dest.write_text(page.replace('/*DATA*/', json.dumps(data, ensure_ascii=False).replace('<', r'\u003c')))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
