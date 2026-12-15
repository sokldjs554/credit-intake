"""Aggregate only, on site. No download, registration, or per-record output."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

from PIL import Image
from serving.application_cells import REGIONS, read_application
from serving.form_rotation import straighten


def records(folder):
    manifest = folder/'labels.json'
    if manifest.is_symlink():
        raise ValueError
    rows = json.loads(manifest.read_text())
    if not isinstance(rows, list) or not rows:
        raise ValueError
    seen, images = set(), set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'id', *REGIONS}:
            raise ValueError
        key = row['id']
        if not re.fullmatch(r'A[0-9]{6}', key) or key in seen:
            raise ValueError
        seen.add(key)
        if any(v is not None and (type(v) is not int or v <= 0) for v in (row[k] for k in REGIONS)):
            raise ValueError
        path = folder/(key+'.png')
        if path.is_symlink():
            raise ValueError
        with Image.open(path, formats=['PNG']) as im:
            if im.width*im.height > 16000000 or im.n_frames != 1:
                raise ValueError
            img = im.convert('L')
        digest = hashlib.sha256(img.tobytes()).digest()
        if digest in images:
            raise ValueError
        images.add(digest)
        yield img, row


def evaluate(folder):
    counts = {k: Counter(correct=0, missed=0, wrong=0, blank_filled=0, blank_preserved=0)
              for k in REGIONS}
    total = complete = 0
    for img, row in records(folder):
        pred = read_application(straighten(img)[0])['fields']
        ok = True
        for field in REGIONS:
            value = pred[field]['agreed']
            expected = row[field]
            if expected is None:
                outcome = 'blank_preserved' if value is None else 'blank_filled'
            elif value is None:
                outcome = 'missed'
            else:
                outcome = 'correct' if value == expected else 'wrong'
            counts[field][outcome] += 1
            ok = ok and value == expected
        complete += int(ok)
        total += 1
    return dict(eligible_for_registration=False, pages=total, exact=complete, counts=counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    try:
        result = evaluate(parser.parse_args().folder)
    except Exception:
        sys.exit('Check the local manifest, aligned PNG files and OCR installation.')
    print(json.dumps(result, indent=2))
