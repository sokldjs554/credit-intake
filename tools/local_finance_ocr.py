"""Private preflight for the published AI Hub examples. No network or per-row exports."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import unicodedata
from time import perf_counter

from PIL import Image
from rapidfuzz.distance import Levenshtein
from serving.domestic import ocr


def path_in(root, name):
    p = (root/name).resolve(strict=True)
    if not p.is_relative_to(root) or not p.is_file():
        raise ValueError
    return p


def unpack(label, source, types):
    if source == '632':
        d = label['Dataset']
        image = d['images']
        for item in d['annotations']:
            poly, b = item['polygon'], item['bbox']
            x, y = b['x'], b['y']
            yield image, image['writer_num'], poly['text'], types[str(poly['type'])], (
                x, y, x + b['width'], y + b['height']), poly['points']
    elif source == '71301' and label['Dataset']['identifier'] == 'IMG_OCR_6_F':
        for item in label['bbox']:
            x, y = item['x'], item['y']
            if len(x) != 4 or len(y) != 4:
                raise ValueError
            yield label['Images'], None, item['data'], 'unspecified', (
                min(x), min(y), max(x), max(y)), [v for pair in zip(x, y) for v in pair]
    else:
        raise ValueError


def check_box(box, pts, w, h):
    x, y, r, b = box
    if (len(pts) != 8 or not all(type(i) is int for i in [*pts, *box])
            or not (0 <= x < r <= w and 0 <= y < b <= h)
            or len(set(zip(pts[::2], pts[1::2]))) != 4
            or not all(0 <= a <= w and 0 <= c <= h for a, c in zip(pts[::2], pts[1::2]))):
        raise ValueError('invalid geometry')
    bounds = (min(pts[::2]), min(pts[1::2]), max(pts[::2]), max(pts[1::2]))
    if any(abs(a-b) > 2 for a, b in zip(bounds, box)):
        raise ValueError('polygon/box mismatch')


def token(value):
    if not isinstance(value, str) or not value.strip() or value.strip().lower() in {'unknown','null','n/a','-'}:
        raise ValueError('missing group')
    return unicodedata.normalize('NFKC', value.strip()).casefold()


def audit(folder, recognize=False, reader=ocr):
    root = folder.resolve(strict=True)
    config = json.loads(path_in(root, 'manifest.json').read_text(encoding='utf8'))
    types = config.get('type_map', {})
    if any(k not in ('hand','print') for k in types.values()):
        raise ValueError
    seen, splits, metrics, counts = set(), {}, defaultdict(Counter), Counter()
    for item in config['pages']:
        split = item['split']
        if split not in ('train','dev','test'):
            raise ValueError
        label = json.loads(path_in(root, item['label']).read_text(encoding='utf-8-sig'))
        with Image.open(path_in(root, item['image']), formats=['PNG','JPEG']) as im:
            if im.width*im.height > 32_000_000 or im.n_frames != 1:
                raise ValueError
            page = im.convert('L')
        digest = sha256(str(page.size).encode()+page.tobytes()).digest()
        if digest in seen:
            raise ValueError('duplicate image')
        seen.add(digest)
        boxes = set()
        for meta, writer, raw, style, box, pts in unpack(label, config['source'], types):
            if page.size != (meta['width'], meta['height']) or box in boxes:
                raise ValueError
            check_box(box, pts, *page.size)
            boxes.add(box)
            for kind, code in [('writer', writer if config['source']=='632' else item['writer']),
                               ('transaction', item['transaction']), ('template', item['template'])]:
                if splits.setdefault((kind, token(code)), split) != split:
                    raise ValueError('group leakage')
            if not isinstance(raw, str) or not raw.strip() or '*' in raw:
                counts['masked_or_empty'] += 1
                continue
            counts[split+'_'+style] += 1
            if recognize and split == 'test':
                t = perf_counter()
                text = unicodedata.normalize('NFC', reader(page.crop(box)).strip())
                ref = unicodedata.normalize('NFC', raw.strip())
                s = metrics[style]
                s['ms'] += round(1000*(perf_counter()-t), 2)
                s['correct' if text == ref else 'wrong' if text else 'hold'] += 1
                s['chars'] += len(ref)
                s['words'] += len(ref.split())
                s['ced'] += Levenshtein.distance(ref, text)
                s['wed'] += Levenshtein.distance(ref.split(), text.split())
        if not boxes:
            raise ValueError
        counts[split+'_pages'] += 1
    if not counts['test_pages'] or (recognize and not metrics):
        raise ValueError
    for s in metrics.values():
        s['CER'], s['WER'] = s['ced']/s['chars'], s['wed']/s['words']
    return dict(eligible_for_registration=False, counts=counts, metrics=metrics)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('private_folder', type=Path)
    parser.add_argument('--ocr', action='store_true')
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.private_folder, args.ocr), indent=2))
    except Exception:
        sys.exit('Local audit stopped. Check schema, dimensions, group IDs, duplicates and OCR installation.')
