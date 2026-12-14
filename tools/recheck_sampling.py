"""Reproduce the student submission and inspect exposure over 100 training batches."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import csv
import io
import json
import platform
import random

from data import pairs, sampling
from tools import checks
from tools.check_sampling import verify_sampling

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT/'records/02'


def replay():
    report = json.loads((RECORD/'submission.json').read_text())
    assert checks.digest((ROOT/'data/pairs.py').read_bytes()) == report['pairs_sha256']
    assert checks.digest((ROOT/'data/sampling.py').read_bytes()) == report['source_sha256']
    tests, counts = verify_sampling(vars(pairs), vars(sampling), checks.fixtures())
    assert tests == report['tests'] and counts == report['synthetic']
    return dict(python=platform.python_version(), tests=tests, synthetic=counts,
                source_sha256=report['source_sha256'], pairs_sha256=report['pairs_sha256'])


def read_train(cache):
    for part in ('mono', 'poly'):
        if cache:
            buf = (cache/f'{part}.csv').read_bytes()
        else:
            url = f'https://huggingface.co/datasets/amazon/doc_split/resolve/{checks.REV}/datasets/{part}_seq/small/train.csv'
            with checks.urlopen(url, timeout=90) as stream:
                buf = stream.read()
        if checks.digest(buf) != checks.SHA[f'{part}/train']:
            raise ValueError('DocSplit manifest hash mismatch')
        groups = defaultdict(list)
        for row in csv.DictReader(io.StringIO(buf.decode())):
            doc = checks.digest(row['original_doc_name'].encode())
            key = checks.digest(f"{doc}|{int(row['local_doc_id_page_ordinal'])}".encode())
            groups[row['parent_doc_name']].append(dict(doc=doc,key=key,kind=row['doc_type'],pos=int(row['page'])))
        for pages in groups.values():
            yield from pairs.make_pairs(pages)


def inspect_sampling(raw):
    saved = raw.copy()
    pool = sampling.unique_train(raw)
    assert raw == saved and pool == list(dict.fromkeys(raw))
    assert len(pool) == len(set(row[:2] for row in raw))
    expected = Counter({"continue":16, "same_type":8, "cross_type":8})
    unique = set(pool)
    snapshot = pool.copy()
    state = random.getstate()
    draws = Counter()
    for seed in range(100):
        batch = sampling.sample_batch(pool, 32, seed)
        assert len(batch) == len(set(batch)) == 32 and set(batch) <= unique
        assert Counter(row[3] for row in batch) == expected
        assert batch == sampling.sample_batch(pool, 32, seed)
        draws.update(batch)
    assert random.getstate() == state and pool == snapshot
    stats = {}
    for key in expected:
        freq = [n for row,n in draws.items() if row[3]==key]
        stats[key] = dict(raw=sum(row[3]==key for row in raw), unique=sum(row[3]==key for row in pool),
                          draws=sum(freq), distinct_drawn=len(freq), max_repeat=max(freq))
    return dict(revision=checks.REV, sha256={k:v for k,v in checks.SHA.items() if k.endswith('/train')},
                raw=len(raw), unique=len(pool), seeds_inclusive=[0,99], batch_size=32, per_batch=dict(expected),
                repeated_within_batch=0, stats=stats)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cache',type=Path)
    parser.add_argument('--local', action='store_true')
    args = parser.parse_args()
    output = replay()
    if not args.local:
        output['docsplit_train'] = inspect_sampling(list(read_train(args.cache)))
        print(output['docsplit_train'])
        (RECORD/'recheck.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
