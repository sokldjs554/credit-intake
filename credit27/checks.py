"""ORAND public test only. Keep images, transcriptions and predictions out of reports."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from time import perf_counter

from PIL import Image
from rapidfuzz.distance import Levenshtein
from serving.application_cells import re
import subprocessad_cell


def cases(root):
    seen = {}
    for bank in 'ab':
        base = root/('CAR-' + bank.upper())
        folder = base/f'{bank}_test_images'
        lines = (base/f'{bank}_test_gt.txt').read_text().splitlines()
        files = {p.name for p in folder.glob('*.png')}
        if len(lines) != len(files):
            raise ValueError("mismatched inventory")
        for i, line in enumerate(lines):
            name, truth = line.split()
            if name not in files or not re.fullmatch('[0-9]+', truth):
                raise ValueError('bad filename, duplicate or invalid transcription')
            files.remove(name)
            path = folder/name
            with Image.open(path) as im:
                pixel = im.convert('L')
                digest = hashlib.sha256(str(im.size).encode()+pixel.tobytes()).digest()
            if digest in seen and seen[digest] != truth:
                raise ValueError('conflicting labels')
            dup = digest in seen
            seen[digest] = truth
            yield bank, i, path, truth, dup


def score(pred, truth, start):
    ms = round((perf_counter()-start)*1000, 3)
    s = '' if pred is None else str(pred)
    outcome = 'hold' if not s else 'correct' if s == truth else 'wrong'
    return [outcome, Levenshtein.distance(truth, s), ms]


def baseline(item):
    bank, i, path, truth, dup = item
    with Image.open(path) as im:
        page = im.convert('L')
    start = perf_counter()
    try:
        result = read_cell(page, (0, 0, *page.size), 1)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        reason = 'timeout' if isinstance(exc, subprocess.TimeoutExpired) else f'engine_{exc.returncode}'
        return dict(bank=bank, row=i, digits=len(truth), duplicate=dup,
                    cell26=score(None, truth, start), reason=reason, first_edits=None)
    metrics = score(result['agreed'], truth, start)
    return dict(bank=bank, row=i, digits=len(truth), duplicate=dup, cell26=metrics,
                reason=result['reason'], first_edits=Levenshtein.distance(
                    truth, str(result['single']) if result['single'] is not None else ''))


def remaining(root, dest):
    items = iter(cases(root))
    if dest.exists():
        with dest.open() as f:
            for line in f:
                row = json.loads(line)
                bank, i, _, truth, dup = next(items)
                if (row['bank'], row['row'], row['digits'], row['duplicate']) != (bank, i, len(truth), dup):
                    raise ValueError('invalid resume position')
    return items


def run_baseline(root, dest, workers):
    os.environ['OMP_THREAD_LIMIT'] = '1'
    pending = remaining(root, dest)
    with dest.open('a') as f, ProcessPoolExecutor(workers) as pool:
        for result in pool.map(baseline, pending, chunksize=8):
            print(json.dumps(result, separators=(',', ':')), file=f, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--workers', type=int, default=3)
    a = p.parse_args()
    run_baseline(a.root, a.out, a.workers)
