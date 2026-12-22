"""Audit local 42 and 43.1 aggregate reports against the distributed kit. No OCR."""
import hashlib
import json
import math
from pathlib import Path
from statistics import median
import sys
from zipfile import ZipFile


def check(ok, label):
    if not ok:
        raise ValueError(label)


def counts(row, n):
    parts = [row[k] for k in ('correct', 'wrong', 'hold')]
    check(all(type(x) is int and x >= 0 for x in parts) and sum(parts) == n, 'counts')
    if 'risk' in row:
        passed = n - row['hold']
        risk = row['wrong'] / passed if passed else None
        check(row['n'] == n and row['risk'] == risk and row['hold_rate'] == row['hold']/n, 'risk')
        check(row['limits_met'] is bool(passed and risk <= .01 and row['hold'] <= n*55//200), 'limits')


def audit(p, r, kit):
    with ZipFile(kit) as z:
        files = {Path(k).name: hashlib.sha256(z.read(k)).hexdigest()
                 for k in z.namelist() if k.endswith(('.py', '/protocol.md'))}
    digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    check(digest == r['code'] and r['version'] == '43.1', 'kit')
    check(r['auto_registration'] is False and r['training']['matched_42'], 'run')
    check(all(r['training'][k] == p['training'][k] for k in ('n', 'loss')), 'training')
    previous = p['fresh']
    replay = r['replay42']['engines']['torch']
    check(all(previous['raw']['cnn_more'][k] == v for k, v in replay['raw'].items()), 'replay raw')
    for mode in ('fixed', 'budget'):
        check(previous['review']['cnn_more'][mode] == replay['previous_'+mode], 'replay '+mode)
    conv = r['conversion']
    check(conv['reloaded'] and conv['max_abs_logits']['fp32'] < .001, 'export')
    counts(r['gate']['fixed'], r['gate']['gate_n'])
    for tag, key in [('42', 'replay42'), ('43', 'fresh')]:
        group = r[key]
        spec = r['selection']['groups'][tag]
        b = spec['balance']
        n = group['n']
        check(n == b['scored'] and group['pages'] == spec['pages'], 'sample')
        check(sum(spec['unscorable'].values()) == b['unscorable'] and
              b['targets'] == n+b['duplicates']+b['unscorable'], 'balance')
        for name, engine in group['engines'].items():
            raw = engine['raw']
            counts(raw, n)
            check(math.isclose(raw['cer'], raw['edits']/raw['chars']), 'cer')
            for mode in ('fixed', 'budget', 'previous_fixed', 'previous_budget'):
                counts(engine[mode], n)
            if r['cut'] is None:
                check(engine['fixed']['hold'] == n, 'null threshold')
            if name != 'torch':
                change = group['vs_torch'][name]
                check(raw['correct'] - group['engines']['torch']['raw']['correct'] ==
                      change['correct_gained']-change['correct_lost'], 'paired counts')
        change = group['vs_torch']['fp32']
        check(group['fp32_same'] and not change['text_changes'] and not change['decision_changes']
              and group['engines']['fp32']['raw'] == group['engines']['torch']['raw'], 'fp32')
    check(r['pdf']['completed'] and r['pdf']['synthetic_only'], 'PDF')
    for name in ('torch', 'fp32', 'int8'):
        f = conv['files'][name]
        rounds = f['rounds_ms']
        check(len(rounds)==3 and all(x['n']==100 for x in rounds), 'rounds')
        a = r['fresh']['engines'][name]
        pdf = r['pdf'][name]
        rows = pdf['rows']
        check(len(rows)==8 and sum(x['passed'] for x in rows)==pdf['passed'], 'PDF totals')
        check({(x['key'], x['repeat']) for x in rows} ==
              {(k, i) for k in ('H07','H02','N05','H06') for i in (1,2)}, 'PDF cases')
        check(all(not x['rows'] for x in rows if x['after']=='needs_review'), 'held write')
        print(name, 'correct', a['raw']['correct'], 'model ms', round(median(x['p50'] for x in rounds),4),
              'crop ms', round(a['crop_ms']['p50'],4), 'PDF', pdf['passed'], '/ 8')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('python tools/audit431.py comparison-42.json comparison-43.json credit431.zip')
    audit(*(json.loads(Path(f).read_bytes()) for f in sys.argv[1:3]), sys.argv[3])
