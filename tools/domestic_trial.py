"""Score one frozen split. Keep source files and downloads outside the repository."""
import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path

import pymupdf as pdf
import torch

from serving import domestic, financial
from serving.split_pdf import split_pdf
from tools.check_quant import cpu_session
from tools.demo_split import make_pdf
from tools.finance_trial import load_pdf
from tools.ir_boundaries import render

ROOT = Path(__file__).resolve().parents[1] / 'records'
BASE = ROOT / '25'


def manifest(name):
    return json.loads((BASE / (name + '.json')).read_text())


def packet_score(labels, truth, types=True):
    starts = {a for a, _, _ in truth} - {1}
    predicted = domestic.spans(labels)
    proposed = {a for a, _, _ in predicted} - {1}
    score = dict(tp=len(starts & proposed), fp=len(proposed - starts), fn=len(starts - proposed),
                 exact=int(starts == proposed), spans=len({s[:2] for s in predicted} & {s[:2] for s in truth}))
    if types:
        score.update(kind=sum(labels[a-1] == t for a, _, t in truth),
                     held=sum(labels[a-1] is None for a, _, _ in truth), joint=len(set(predicted) & set(truth)))
    return score


def inspect_forms(args):
    graph = args.cache / 'packet11-int8.onnx'
    digest = json.loads((ROOT / '11/split.json').read_text())['model_sha256']
    if hashlib.sha256(graph.read_bytes()).hexdigest() != digest:
        raise ValueError('unexpected baseline')
    session = cpu_session(graph)
    packets = []
    seen = set()
    for group in manifest('forms'):
        if group['split'] != args.split:
            continue
        truth, keys = [], []
        with pdf.open() as merged:
            for row in group['documents']:
                keys.append(row['key'])
                data = load_pdf(args.folder, row, args.download)
                with pdf.open(stream=data, filetype='pdf') as doc:
                    if len(doc) != row['pages']:
                        raise ValueError('page count')
                    truth.append((len(merged)+1, len(merged)+len(doc), row['kind']))
                    merged.insert_pdf(doc)
            for page in merged:
                gray = page.get_pixmap(matrix=pdf.Matrix(.6, .6), colorspace=pdf.csGRAY)
                page_id = hashlib.sha256(gray.samples).hexdigest()
                if page_id in seen:
                    raise ValueError('repeated page')
                seen.add(page_id)
            pred = domestic.form_headers(merged)
            images = render(merged.tobytes(), len(merged))
        old, _ = split_pdf(make_pdf(images), session)
        modes = {k: pred[k] for k in ('native', 'ocr', 'fused')}
        modes['int8'] = [True] + [v >= 0 for v in old['logits']]
        modes['every'] = [True] * len(images)
        score = {k: packet_score(v, truth, k not in ('every', 'int8')) for k, v in modes.items()}
        packets.append(dict(keys=keys, truth=truth, predictions=pred, logits=old['logits'],
                            gate=old['status'], scores=score))
    totals = {}
    for key in packets[0]['scores']:
        counts = Counter()
        for p in packets:
            counts.update(p['scores'][key])
        denom = 2*counts['tp'] + counts['fp'] + counts['fn']
        totals[key] = dict(counts, f1=round(2*counts['tp']/denom, 4) if denom else None)
    return dict(totals=totals, packets=packets)


def score_cell(value, box, amount, x, y):
    if value is None:
        return 'hold'
    cx, cy = domestic.center(box)
    near = abs(cx*1.4-x) <= 25 and abs(cy*1.4-y) <= 10
    return 'correct' if near and Decimal(value) == Decimal(amount) else 'wrong'


def legacy(data, row, models):
    try:
        gray = financial.patches(data, row['page'])
    except ValueError as e:
        if 'only landscape A4' not in str(e):
            raise
        return {k: dict(value=None, reason='unsupported_size') for k in domestic.FIELDS['group']}
    result = financial.extract(gray, *models)['fields']
    for field in result.values():
        if 'box' in field:
            field['box'] = [v/2.8 + (60 if i%2 else 0) for i, v in enumerate(field['box'])]
    return result


def development_examples():
    """Reuse two documented errors from 23 only in dev. Undo its top crop."""
    for row in json.loads((ROOT/'23/sheets.json').read_text()):
        if row['key'] in ('b1', 'b5'):
            year, q = row['period'].split('Q')
            yield dict(row, split='dev', scope='group', period=q+'Q'+year[-2:],
                       y=[v+84 for v in row['y']])


def inspect_tables(args):
    models = [financial.load(ROOT/'23/models', task, 'tuned') for task in ('layout', 'kie')]
    results, totals = [], {}
    for row in manifest('statements') + list(development_examples()):
        if row['split'] != args.split:
            continue
        data = load_pdf(args.folder, row, args.download)
        scope = row['scope']
        with pdf.open(stream=data, filetype='pdf') as doc:
            pred = domestic.statement(doc[row['page']-1], scope, row['period'])
        modes = {m: {k: dict(value=v.get(m), box=v.get('box')) for k, v in pred['fields'].items()}
                 for m in ['native', 'ocr', 'confirmed']}
        if scope == 'group':
            modes['tuned'] = legacy(data, row, models)
        scores = {}
        for name, rows in modes.items():
            states = [score_cell(rows[k]['value'], rows[k].get('box'), amount, row['x'], y)
                      for k, amount, y in zip(domestic.FIELDS[scope], row['values'], row['y'], strict=True)]
            scores[name] = states
            counts = totals.setdefault(scope, {}).setdefault(name, Counter(correct=0, wrong=0, hold=0, complete=0))
            counts.update(states)
            counts['complete'] += int(states == ['correct']*3)
        results.append(dict(key=row['key'], prediction=pred, tuned=modes.get('tuned'), scores=scores))
    return dict(totals=totals, documents=results)


def main():
    parser = argparse.ArgumentParser()
    for k in ('folder', 'cache', 'out'):
        parser.add_argument(k, type=Path)
    parser.add_argument('--download', action='store_true')
    parser.add_argument('--split', choices=('dev', 'eval'), required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    result = dict(split=args.split, forms=inspect_forms(args), statements=inspect_tables(args))
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n')
    print(result['forms']['totals'], result['statements']['totals'])


if __name__ == '__main__':
    main()
