"""Self-contained, offline evidence viewer for saved first-page decisions."""
from tools.title_forms import OUT,ROOT,render,pixels
import json,base64
from io import BytesIO

def build(dest):
    docs={d['id']:d for d in json.loads((OUT/'manifest.json').read_text())['documents']}
    results=json.loads((OUT/'results.json').read_text())
    for r in results['rows']:
        d=docs[r['doc']]
        img=render(d,1,r['condition'])
        assert pixels(img)==d['image_hashes'][r['condition']][0]
        b=BytesIO()
        img.save(b,'PNG')
        r['img']=base64.b64encode(b.getvalue()).decode()
        r['kind']=d['kind']
    html=(ROOT/'templates/title_report.html').read_text()
    dest.write_text(html.replace('__DATA__',json.dumps(results,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')))

if __name__=='__main__':
    from pathlib import Path
    import sys
    build(Path(sys.argv[1]))
