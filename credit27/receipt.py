"""Public CORD-v2 receipts. Predict first, score only annotated single-valued fields."""
import argparse
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from time import perf_counter

import cv2
import numpy as np
from PIL import Image, ImageOps

from serving.form_rotation import straighten

CORD = '51c65f1788faff392abe2a0b55b023eb23e9be551c509138eaa3a832514224e7'
KEYS = {'total_price': {'total', 'grandtotal', 'jumlah'},
        'cashprice': {'cash', 'tunai', 'bayar'},
        'changeprice': {'change', 'kembali', 'kembalian'}}


def envelope(points):
    x, y = zip(*points)
    return [float(min(x)), float(min(y)), float(max(x)), float(max(y))]


def iou(a, b):
    area = lambda r: max(0., r[2]-r[0])*max(0., r[3]-r[1])
    inter = area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    return inter / max(1., area(a) + area(b) - inter)


def truth(d, field):
    value = d['gt_parse']['total'].get(field)
    lines = [l for l in d['valid_line'] if l['category'] == 'total.'+field]
    if not lines and value is None:
        return 'unlabelled', None
    if len(lines) != 1 or not isinstance(value, str) or not value.strip():
        return 'ambiguous', None
    words = [w for w in lines[0]['words'] if not w['is_key']]
    if not words or ''.join(w['text'] for w in words).replace(' ', '') != value.replace(' ', ''):
        return 'label_conflict', None
    rect = envelope([(w['quad']['x'+i], w['quad']['y'+i]) for w in words for i in '1234'])
    if iou(rect, rect) == 0:
        return 'bad_box', None
    return 'labelled', (value, rect)


def predict(page, angle):
    import pytesseract
    scale = min(2., 1800/max(page.size))
    page2 = page.resize(tuple(max(1, round(n*scale)) for n in page.size), Image.Resampling.LANCZOS)
    t = pytesseract.image_to_data(ImageOps.autocontrast(page2), config='--psm 6',
                                  output_type=pytesseract.Output.DICT, timeout=45)
    lines = defaultdict(list)
    for i, word in enumerate(t['text']):
        if word.strip():
            lines[tuple(t[k][i] for k in ('block_num','par_num','line_num'))].append(i)
    choices = defaultdict(list)
    inv = cv2.getRotationMatrix2D((page.width/2, page.height/2), -angle, 1.)
    for ids in lines.values():
        for field, keys in KEYS.items():
            pos = [j for j, i in enumerate(ids) if re.sub('[^a-z]', '', t['text'][i].lower()) in keys]
            if not pos or (field == 'total_price' and any('sub' in t['text'][i].lower() for i in ids)):
                continue
            amounts = [i for i in ids[pos[-1]+1:] if re.search('[0-9]', t['text'][i])]
            if len(amounts) != 1:
                continue
            i = amounts[0]
            x, y, w, h = [t[k][i] for k in ('left', 'top', 'width', 'height')]
            box = envelope([inv @ [a*page.width/page2.width, b*page.height/page2.height, 1.]
                            for a in (x, x+w) for b in (y, y+h)])
            choices[field].append((t['text'][i], box))
    return {k: v[0] for k, v in choices.items() if len(v) == 1}


def evaluate(path, output):
    with path.open('rb') as f:
        if sha256(f.read()).hexdigest() != CORD:
            raise ValueError('Unexpected test file')
    import pyarrow.parquet as pq
    data = pq.read_table(path)
    seen = set()
    with output.open('x') as f:
        for i, record in enumerate(data.to_pylist()):
            page = Image.open(BytesIO(record['image']['bytes'])).convert('L')
            digest = sha256(page.tobytes()).digest()
            row = dict(row=i, duplicate=digest in seen, width=page.width, height=page.height)
            seen.add(digest)
            d = json.loads(record['ground_truth'])
            for mode in ('base','straight'):
                start = perf_counter()
                image, angle = (page, 0.) if mode == 'base' else straighten(page)
                pred = predict(image, angle)
                out = dict(ms=round(1000*(perf_counter()-start), 2), angle=angle)
                for name in KEYS:
                    label, ref = truth(d, name)
                    if ref is None:
                        out[name] = [label, None, name in pred]
                    elif name not in pred:
                        out[name] = ['hold', 0., False]
                    else:
                        value, box = pred[name]
                        out[name] = ['correct' if value == ref[0] else 'wrong',
                                     round(iou(box, ref[1]), 7), True]
                row[mode] = out
            print(json.dumps(row, separators=(',', ':')), file=f, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('test', type=Path)
    p.add_argument('output', type=Path)
    args = p.parse_args()
    evaluate(args.test, args.output)
