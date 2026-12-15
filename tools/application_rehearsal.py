"""Public bank example and fictional printed entries only. Do not supply customer data."""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageFilter
import pymupdf as pdf

from serving.application_cells import read_application, read_cell, REGIONS
from tools.finance_trial import load_pdf

ROOT = Path(__file__).resolve().parents[1]
SCALE = 4


def render(doc, n):
    pix = doc[n-1].get_pixmap(matrix=pdf.Matrix(SCALE, SCALE), colorspace=pdf.csGRAY)
    return Image.frombytes('L', (pix.width, pix.height), pix.samples)


def fill(blank, values):
    img = blank.copy()
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype('DejaVuSans.ttf', 9*SCALE)
    for box, value in zip(REGIONS.values(), values, strict=True):
        if value is None:
            continue
        x, y, right, bottom = box
        text = format(value, ',')
        if draw.textlength(text, font=font) >= (right-x)*SCALE:
            raise ValueError('entry overflow')
        draw.text(((x+right)*SCALE/2, (y+bottom)*SCALE/2), text, font=font,
                  fill=32, anchor='mm')
    return img


def transform(img, condition):
    if condition == 'printed':
        return img
    if condition == 'tilted':
        img = img.rotate(1.8, resample=Image.Resampling.BICUBIC, fillcolor=255)
    elif condition != 'scan':
        raise ValueError(condition)
    scan = img.resize((893, 1263), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(.45))
    buf = BytesIO()
    scan.save(buf, 'JPEG', quality=50)
    return Image.open(buf).convert('L')


def status(expected, actual):
    if expected is None:
        return 'blank_preserved' if actual is None else 'blank_filled'
    if actual is None:
        return 'missed'
    return 'correct' if expected == actual else 'wrong'


def summarize(rows, mode):
    totals = Counter(correct=0, wrong=0, missed=0, blank_preserved=0, blank_filled=0, exact=0)
    for row in rows:
        states = [status(f['expected'], f[mode]) for f in row['fields'].values()]
        totals.update(states)
        totals['exact'] += int(all(s in ('correct', 'blank_preserved') for s in states))
    return dict(totals)


def evaluate(folder, download):
    spec = json.loads((ROOT/'records/26/plan.json').read_text())
    public, fake = spec['f360'], spec['f363']
    bank = {}
    with pdf.open(stream=load_pdf(folder, public, download), filetype='pdf') as doc:
        for n, k, rect, value in public['labels']:
            bank[k] = dict(expected=value, **read_cell(render(doc, n), rect, SCALE))
    with pdf.open(stream=load_pdf(folder, fake, download), filetype='pdf') as doc:
        blank = render(doc, 1)
    entries = {}
    for condition in fake['conditions']:
        rows = []
        for i, values in enumerate(fake['cases']):
            pred = read_application(transform(fill(blank, values), condition))
            for field, value in zip(pred['fields'].values(), values, strict=True):
                field['expected'] = value
            rows.append(dict(case=i+1, **pred))
        entries[condition] = dict(rows=rows, **{m: summarize(rows, m) for m in ('single', 'agreed')})
        print(condition, entries[condition]['single'], entries[condition]['agreed'], flush=True)
    return dict(customer_documents=0, eligible_for_registration=False,
                public_example=bank, fictional=entries)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    report = evaluate(args.folder, args.download)
    args.output.write_text(json.dumps(report, indent=2)+'\n')
