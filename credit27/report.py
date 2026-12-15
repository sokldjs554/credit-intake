"""Recount redacted observations. Abort on partial runs or mismatched pairing."""
from collections import Counter
import json
from pathlib import Path
import sys
import numpy as np

METHODS = ('cell26', 'clean', 'noise', 'straight', 'review')


def rate(a,b):
    return round(a/b, 6) if b else None


def timing(times):
    return dict(p50_ms=round(float(np.median(times)),3),
                p95_ms=round(float(np.percentile(times,95)),3))


def digits(rows, key):
    count = Counter(r[key][0] for r in rows)
    edits = sum(r[key][1] for r in rows)
    n = len(rows)
    if count['correct'] + count['wrong'] + count['hold'] != n:
        raise ValueError
    return dict(n=n, correct=count['correct'], wrong=count['wrong'], hold=count['hold'],
                CER=rate(edits,sum(r['digits'] for r in rows)), WER=rate(n-count['correct'],n),
                **timing([r[key][2] for r in rows]))


def movement(rows, before, after):
    return dict(Counter(r[before][0]+'>'+r[after][0] for r in rows))


def checks(base, models):
    records = []
    keys = [(a,i) for a,n in [('a',3784),('b',2926)] for i in range(n)]
    for b, m, k in zip(base, models, keys, strict=True):
        if (b['bank'],b['row']) != k or any(b[x] != m[x] for x in ('bank','row','digits','duplicate')):
            raise ValueError('unpaired')
        records.append({**m, **b})
    buckets = {'all': records, 'unique': [r for r in records if not r['duplicate']]}
    for name, test in [('A', lambda r:r['bank']=='a'), ('B',lambda r:r['bank']=='b'),
                       ('short_2_4',lambda r:r['digits']<5), ('long_5_8',lambda r:r['digits']>=5),
                       ('contrast_lt100',lambda r:r['contrast']<100),
                       ('contrast_ge100',lambda r:r['contrast']>=100), ('rotated',lambda r:r['angle']!=0)]:
        buckets[name] = [r for r in records if test(r)]
    return dict(metrics={g:{m:digits(rs,m) for m in METHODS} for g,rs in buckets.items() if rs},
                reasons=Counter(r['reason'] for r in records),
                lengths=Counter(r['digits'] for r in records),
                duplicate=sum(r['duplicate'] for r in records),
                augmentation=movement(records,'clean','noise'), rotation=movement(records,'noise','straight'))


def receipts(data):
    if [r['row'] for r in data] != list(range(100)):
        raise ValueError('incomplete')
    fields = ('total_price','cashprice','changeprice')
    result = dict(duplicates=sum(r['duplicate'] for r in data),
                  rotated=sum(r['straight']['angle']!=0 for r in data))
    for mode in ('base','straight'):
        rows = [r[mode] for r in data]
        complete = [r for r in rows if all(r[k][1] is not None for k in fields)]
        out = dict(**timing([r['ms'] for r in rows]), complete=len(complete),
                   exact=sum(all(r[k][0]=='correct' for k in fields) for r in complete))
        for field in fields:
            counts = Counter(r[field][0] for r in rows)
            scored = [r[field] for r in rows if r[field][1] is not None]
            n = len(scored)
            predicted = sum(p for _,_,p in scored)
            tp = sum(overlap >= .5 for _,overlap,_ in scored)
            out[field] = dict(counts=counts, n=n, accuracy=rate(counts['correct'],n),
                              tp=tp, fp=predicted-tp, fn=n-tp, precision=rate(tp,predicted),
                              recall=rate(tp,n), f1=rate(2*tp,predicted+n),
                              mean_iou=rate(sum(s[1] for s in scored),n),
                              located_exact=sum(v=='correct' and i>=.5 for v,i,_ in scored))
        result[mode] = out
    return result


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


if __name__ == '__main__':
    root = Path(sys.argv[1])
    print(json.dumps(dict(eligible_for_registration=False,
                          check_ocr=checks(read(root/'cell26.jsonl'),read(root/'models.jsonl')),
                          receipt_kie=receipts(read(root/'receipts.jsonl'))), indent=2))
