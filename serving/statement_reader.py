"""Evidence for the demonstration tables only. Never used for the registration decision."""
import csv
import io
import os
import re
import subprocess
from contextlib import closing
from hashlib import sha256

from PIL import Image
import pypdfium2 as pdfium


def parse_amount(raw):
    negative = raw.startswith('(') and raw.endswith(')')
    token = raw[1:-1] if negative else raw
    if not re.fullmatch(r'(?:0|[1-9][0-9]{0,2}(?:,[0-9]{3})*)', token):
        return None
    value = int(token.replace(',', ''))
    return -value if negative else value


def column(image, boxes, allow_dash=False):
    """Read one column. Keep TSV y coordinates so a missing cell never shifts later rows."""
    stride = 64
    tile = Image.new('L', (254, stride*len(boxes)), 255)
    dashes = set()
    for i, box in enumerate(boxes):
        cell = image.crop(box).convert('L')
        bounds = cell.point(lambda p: 255 if p < 158 else 0).getbbox()
        if allow_dash and bounds and bounds[3]-bounds[1] <= 4 and 9 <= bounds[2]-bounds[0] <= 19:
            dashes.add(i)
        else:
            tile.paste(cell,(10,i*stride+4))
    buf = io.BytesIO()
    tile.save(buf,'PNG')
    proc = subprocess.run(['tesseract','stdin','stdout','-l','eng','--psm','6',
                           '-c','tessedit_char_whitelist=0123456789,()','tsv'],
                          input=buf.getvalue(),capture_output=True,check=True,
                          timeout=20,env=dict(os.environ,OMP_THREAD_LIMIT='1'))
    words = [[] for _ in boxes]
    for item in csv.DictReader(io.StringIO(proc.stdout.decode()),delimiter='\t'):
        if item['level']!='5' or not item['text'].strip():
            continue
        index = (int(item['top']) + int(item['height'])//2)//stride
        if 0 <= index < len(words):
            words[index].append(item['text'])
    out = []
    for i, texts in enumerate(words):
        dash = i in dashes and not texts
        raw = '–' if dash else ' '.join(texts)
        out.append(dict(box=boxes[i], raw=raw, value=parse_amount(raw), dash=dash))
    return out


def read_tables(raw, record):
    if sha256(raw).hexdigest()!=record['sha256']:
        raise ValueError('different PDF')
    tables = {}
    with closing(pdfium.PdfDocument(raw)) as pdf:
        for doc in record['docs']:
            kind = doc['adapted']['joint']
            first = doc['range']['first']
            if kind not in (2,4) or doc['range']['last']!=first+3:
                continue
            for offset in (1,2,3):
                n = first + offset
                if kind == 2:
                    step, count = (45,16) if offset==1 else (51,14)
                    y, xs = 499, [(460,689),(712,942)]
                else:
                    y, step, count = 400, 70, 10
                    xs = [(367,550),(557,743),(752,942)]
                with closing(pdf[n-1]) as page, closing(page.render(scale=3)) as bm:
                    image = bm.to_pil().convert('RGB')
                cols = []
                for left,right in xs:
                    pad = 9 if kind == 4 else 3
                    boxes = [[left,y+k*step+pad,right,y+(k+1)*step-pad-1] for k in range(count)]
                    cols.append(column(image,boxes,kind==4 and len(cols)<2))
                tables[str(n)] = dict(kind=kind, offset=offset, rows=[list(v) for v in zip(*cols)])
                if kind==2:
                    from tools.statement_data import LABELS, TITLES
                    tables[str(n)].update(labels=list(LABELS[offset-1]), title=TITLES[offset-1])
                else:
                    tables[str(n)].update(opening=column(image, [[752,280,942,332]])[0],
                                          labels=[str(10*(offset-1)+i+1) for i in range(10)],
                                          title='입출금 거래내역')
    return tables
