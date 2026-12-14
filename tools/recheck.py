"""Verify the submitted source and recompute aggregates without using the test split."""
from pathlib import Path
import json
import platform
import runpy
import sys
from unittest.mock import patch
from tools import checks

ROOT = Path(__file__).resolve().parents[1]


def main():
    folder = ROOT / 'records/01'
    report = json.loads((folder / 'submission.json').read_text())
    path = ROOT / 'data/pairs.py'
    digest = checks.digest(path.read_bytes())
    assert digest == report['source_sha256']
    user = runpy.run_path(str(path))
    tests = checks.check(user)
    synthetic = checks.summarize(user, checks.fixtures())
    assert tests == report['tests'] and synthetic == report['synthetic']
    print('제출 기록 일치', synthetic)
    if '--local' in sys.argv:
        return
    counts = {}
    original = checks.summarize

    def inspect(module, groups):
        stats = original(module, groups)
        types = {}
        for pages in groups:
            for left, right, bit, kind in module['make_pairs'](pages):
                key = left, right
                assert types.setdefault(key, (bit, kind)) == (bit, kind)
        stats['unique_labels'] = dict(checks.Counter(kind for _, kind in types.values()))
        return stats

    with patch.object(checks, 'summarize', inspect):
        counts = checks.public_data(user)
    info = dict(source_sha256=digest, python=platform.python_version(), tests=tests,
                synthetic=synthetic, revision=checks.REV, csv_sha256=checks.SHA,
                docsplit=counts)
    print(counts['train'],counts['validation'])
    (folder / 'recheck.json').write_text(json.dumps(info, ensure_ascii=False, indent=2)+'\n')


if __name__ == '__main__':
    main()
