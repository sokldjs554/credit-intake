"""Offline side-by-side inspection of stored OCR, boxes and frozen decisions."""
import json,base64,sys
from io import BytesIO
from pathlib import Path
from tools.amount_trial import OUT,ROOT,draw,pixels

def build(dest):
    docs=json.loads((OUT/'manifest.json').read_text())['docs']
    result=json.loads((OUT/'results.json').read_text())
    cases=[]
    for i,d in enumerate(docs):
        entry=dict(key=d['key'],expected=d['expected'],fields=d['fields'])
        for mode in ['clean','blur']:
            r=result[mode]['rows'][i]
            assert r['key']==d['key']
            im,_=draw(d,mode)
            assert pixels(im)==d['hashes'][mode]
            stream=BytesIO()
            im.save(stream,format='PNG')
            entry[mode]=dict(**r,png=base64.b64encode(stream.getvalue()).decode())
        cases.append(entry)
    src=(ROOT/'templates/amount_report.html').read_text()
    dest.write_text(src.replace('__ROWS__',json.dumps(cases,ensure_ascii=False).replace('</','<\\/')))

if __name__=='__main__':
    build(Path(sys.argv[1]))
