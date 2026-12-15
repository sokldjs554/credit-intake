"""Review-only probes on Korean bank forms and preselected financial statements."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from io import BytesIO
import os
import re
import subprocess
import unicodedata

import pymupdf as pdf
from PIL import Image, ImageOps

FIELDS = {'group': ('순영업수익', '이자이익', '비이자이익'),
          'bank': ('영업수익', '이자수익', '영업비용')}
TITLE = re.compile('동의서|신청서|위임장|확인서|조정안|조정서|통지문|요구서|의뢰서')
PERIOD = re.compile(r'(?:FY|[1-4]Q|[12]H)[0-9]{2}(?:\(누적\))?')
NUMBER = re.compile(r'(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+)(?:\.[0-9]+)?')


def ocr(img, numeric=False):
    args = ['tesseract', 'stdin', 'stdout', '-l', 'eng' if numeric else 'kor+eng',
            '--psm', '7' if numeric else '6']
    buf = BytesIO()
    img.save(buf, format='PNG')
    result = subprocess.run(args, input=buf.getvalue(), capture_output=True, check=True,
                            timeout=30, env=dict(os.environ, OMP_THREAD_LIMIT='1'))
    return result.stdout.decode().strip()


def compact(text):
    return re.sub('[^가-힣]', '', unicodedata.normalize('NFKC', text))


def classify(text):
    if text.lstrip().startswith(("□", "☐", "■")):
        return None
    title = compact(text)[:75]
    kinds = set()
    for m in TITLE.finditer(title):
        if m.start() > 49 or title[m.end():].startswith(('를', '는', '의', '상', '에서')):
            continue
        kinds.add({'동의서': 'consent', '신청서': 'application'}.get(m.group(), 'other'))
    return next(iter(kinds)) if len(kinds) == 1 else None


def fuse(native, raster):
    if native and raster and native != raster:
        return None, 'title_conflict'
    if native:
        return native, 'native_and_ocr' if raster else 'native'
    return (raster, 'ocr') if raster else (None, 'no_title')


def form_headers(doc):
    """Ignore original PDF file breaks. Only the page's top band is observed."""
    native, images = [], []
    for page in doc:
        box = page.rect
        box.y1 *= .20
        native.append(classify(page.get_text(clip=box, sort=True)))
        scale = 1320 / page.rect.width
        pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), clip=box, colorspace=pdf.csGRAY)
        images.append(Image.frombytes('L', (pix.width, pix.height), pix.samples))
    with ThreadPoolExecutor(max_workers=3) as pool:
        raster = [classify(t) for t in pool.map(ocr, images)]
    combined = [fuse(a, b) for a, b in zip(native, raster, strict=True)]
    return dict(eligible_for_registration=False, native=native, ocr=raster,
                fused=[c for c, _ in combined], reasons=[r for _, r in combined])


def spans(labels):
    starts = [0] + [i for i, v in enumerate(labels) if i and v] + [len(labels)]
    return [(a + 1, b, labels[a]) for a, b in zip(starts, starts[1:])]


def center(w):
    return ((w[0]+w[2])/2, (w[1]+w[3])/2)


def number(text):
    return text.replace(',', '') if NUMBER.fullmatch(text) else None


def locate(words, fields, period):
    """Locate leftmost reporting period first. Never fill from adjacent periods."""
    def hold(reason):
        return {f: dict(reason=reason) for f in fields}

    headers = [w for w in words if PERIOD.fullmatch(w[4])]
    if not headers:
        return hold('missing_period')
    first_y = min(center(w)[1] for w in headers)
    row = sorted((w for w in headers if abs(center(w)[1]-first_y) <= 4), key=center)
    if len(row) < 2 or row[0][4].split('(')[0] != period:
        return hold('period_mismatch')
    x = center(row[0])[0]
    width = center(row[1])[0] - x
    if width < 20:
        return hold('ambiguous_columns')
    left, right = x-width/2, x+width/2
    labels = [w for w in words if w[2] <= left and center(w)[1] > first_y+5]
    result = {}
    for field in fields:
        hits = []
        for word in labels:
            y = center(word)[1]
            line = sorted((w for w in labels if abs(center(w)[1]-y) < 4), key=center)
            if word != line[0] or ''.join(w[4] for w in line) != field:
                continue
            hits.append(y)
        if len(hits) != 1:
            result[field] = dict(reason='duplicate_label' if hits else 'missing_label')
            continue
        cells = [w for w in words if left < center(w)[0] < right and abs(center(w)[1]-hits[0]) < 4]
        if len(cells) != 1 or number(cells[0][4]) is None:
            result[field] = dict(reason='missing_or_ambiguous_amount')
            continue
        w = cells[0]
        result[field] = dict(box=list(w[:4]), native=number(w[4]), reason='native')
    return result


def confirm(native, raw):
    value = number(raw)
    if value is None:
        return None, 'unreadable_ocr'
    if Decimal(native) != Decimal(value):
        return None, 'ocr_conflict'
    return native, 'agreement_review_only'


def statement(page, scope, period):
    rows = locate(page.get_text('words'), FIELDS[scope], period)
    for record in rows.values():
        if 'box' not in record:
            continue
        x, y = center(record['box'])
        dx = (record['box'][2]-record['box'][0])/2 + 1.5
        clip = pdf.Rect(x-dx, y-6, x+dx, y+8)
        pix = page.get_pixmap(matrix=pdf.Matrix(5, 5), clip=clip)
        image = Image.frombytes('RGB', (pix.width, pix.height), pix.samples).getchannel('R')
        raw = ocr(ImageOps.expand(ImageOps.autocontrast(image), border=20, fill=255), True)
        record['ocr'] = number(raw)
        record['confirmed'], record['reason'] = confirm(record['native'], raw)
    return dict(eligible_for_registration=False, fields=rows)
