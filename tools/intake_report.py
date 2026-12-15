"""Pack fixed synthetic PDF previews and the stored run. No service or network required."""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import base64,json,sys
from pathlib import Path
import pypdfium2 as pdfium
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'records/21'


def build(folder,output):
    report=json.loads((DIR/'results.json').read_text())
    docs=json.loads((DIR/'manifest.json').read_text())['cases']
    dev=json.loads((DIR/'dev.json').read_text())
    records=report['records']+[dict(key='DEV',result=dev)]
    follow=json.loads((DIR/'number/results.json').read_text())
    records+=follow['records']
    docs+=json.loads((DIR/'number/manifest.json').read_text())['cases']
    replay=json.loads((DIR/'h07_replay.json').read_text())
    data={}
    for r in records:
        key=r['key']
        pdf=(folder/key/'input.pdf').read_bytes()
        item=r['result']
        assert sha256(pdf).hexdigest()==item['sha256']
        selected={d['range']['first'] for d in item['docs']} or {p for p,_ in item['split']['reasons']}
        images={}
        with closing(pdfium.PdfDocument(pdf)) as source:
            for n in sorted(selected):
                with closing(source[n-1]) as pg,closing(pg.render(scale=3)) as bitmap:
                    im=bitmap.to_pil().convert('RGB').resize((672,940),Image.Resampling.LANCZOS)
                buf=BytesIO()
                im.save(buf,'PNG')
                images[n]='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
        data[key]=dict(run=item,images=images,scores=r.get('score',{}),spec=next((d for d in docs if d['key']==key),{}))
    src=(ROOT/'templates/intake_report.html').read_text()
    output.write_text(src.replace('/*DATA*/',json.dumps(dict(cases=data,summary=report['summary'],follow=follow['summary'],replay=replay),
                                                       ensure_ascii=False).replace('<',r'\u003c')))


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
