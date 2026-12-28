"""Package the H02 synthetic demo and five unmodified components of that PDF."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from pypdf import PdfReader, PdfWriter
from serving.split_pdf import render_pages
from webapp.server import PRINT


def build(samples, html, dest):
    record = json.loads((PRINT/'H02.json').read_text(encoding='utf-8'))
    source = samples/'H02'/'input.pdf'
    assert sha256(source.read_bytes()).hexdigest() == record['sha256']
    assert record['sha256'] in html.read_text(encoding='utf-8')
    dest.mkdir(exist_ok=True, parents=True)
    (dest/'index.html').write_bytes(html.read_bytes())
    (dest/'sample.pdf').write_bytes(source.read_bytes())
    pdf = PdfReader(source)
    _, images = render_pages(source.read_bytes())
    names = ['index.html', 'sample.pdf']
    for k, label in enumerate(['application','business','financial','tax','account']):
        doc = next(d for d in record['docs'] if d['adapted']['joint'] == k)
        start, end = doc['range']['first']-1, doc['range']['last']
        writer = PdfWriter()
        for i in range(start,end):
            writer.add_page(pdf.pages[i])
        filename = label+'.pdf'
        writer.write(dest/filename)
        _, pages = render_pages((dest/filename).read_bytes())
        for img, expected in zip(pages, images[start:end], strict=True):
            assert img.tobytes() == expected.tobytes()
        names.append(filename)
    output = dest/'credit-packet.zip'
    with ZipFile(output,'w',ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(dest/name,name)
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        for name in names:
            assert archive.read(name) == (dest/name).read_bytes()


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for arg in ('samples','html','dest'):
        p.add_argument(arg,type=Path)
    args = p.parse_args()
    build(args.samples,args.html,args.dest)
