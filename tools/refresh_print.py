"""Rebuild and replay the seven synthetic review packets, separately from stage 21."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import torch

from models.document import train_step
from serving.intake import Pipeline, ROOT
from serving.numeric_review import reread
from serving.split_pdf import render_pages
from tools.credit_forms import packet
from tools.intake_samples import LENGTHS, TRAIN
from tools.intake_trial import DIR, STAMP, send_mock
from tools.recheck_packet import normalized

OUT = ROOT / 'records' / 'ui-127'
KEYS = ('H07', 'H02', 'H03', 'H06', 'N01', 'N05', 'N08')


def cases():
    for folder in (DIR, DIR/'number'):
        for row in json.loads((folder/'manifest.json').read_text())['cases']:
            if row['key'] in KEYS:
                yield row


def files(dest):
    dest.mkdir(parents=True, exist_ok=False)
    for row in cases():
        company = (row['name'].replace('가상', '가상 ', 1), row['number'],
                   f"{row['amount']//1000:,} 천원")
        folder = dest/row['key']
        folder.mkdir()
        raw = packet(row['case'], company)
        (folder/'input.pdf').write_bytes(raw)
        yield row, raw


def train(pipe, dest):
    # Only the style-specific linear layer changes. The encoder stays in eval mode.
    old = pipe.heads['adapted']
    pipe.heads['baseline'] = old
    from copy import deepcopy
    head = deepcopy(old)
    chunks, spans, targets, hashes = [], [], [], []
    assert not {c[1] for c in TRAIN} & {r['number'] for r in cases()}
    pos = 1
    for company in TRAIN:
        pdf = packet('normal', company)
        hashes.append(sha256(pdf).hexdigest())
        _, images = render_pages(pdf)
        with torch.no_grad():
            chunks.append(pipe.encoder(normalized(images, range(len(images)))))
        for k, (_, size) in enumerate(LENGTHS):
            spans.append((pos, pos+size-1))
            targets.append(k)
            pos += size
    features = torch.cat(chunks)
    labels = torch.tensor(targets)
    opt = torch.optim.Adam(head.parameters(), lr=.003)
    losses = [train_step(head, opt, features, spans, labels) for _ in range(80)]
    pipe.heads['adapted'] = head.eval()
    state = {name:{k:v.tolist() for k,v in model.state_dict().items()}
             for name, model in pipe.heads.items()}
    (dest/'heads.json').write_text(json.dumps(state, separators=(',',':'))+'\n')
    write(dest/'training.json', dict(training_pdfs=hashes, documents=len(targets),
          initial_sha256=sha256((DIR/'heads.json').read_bytes()).hexdigest(), lr=.003, losses=losses))
    print('training', len(targets), losses[0], losses[-1], flush=True)


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


def run(cache, lang, samples, dest):
    dest.mkdir(parents=True, exist_ok=False)
    pipe = Pipeline(cache, lang, DIR/'heads.json')
    train(pipe, dest)
    summary = {}
    for spec, raw in files(samples):
        key = spec['key']
        initial, _ = pipe.analyze(raw, STAMP, print_layout=True)
        result = reread(raw, initial)
        from serving.statement_reader import read_tables
        result['ledger'] = read_tables(raw, result)
        result['previous'] = initial['adapted']
        result['http'] = send_mock(result)
        write(dest/(key+'.json'), result)
        docs = result['docs']
        summary[key] = dict(sha256=result['sha256'], pages=len(result['split']['raw']),
                            status=result['split']['status'], expected=spec['types'],
                            old_head=[d['baseline']['joint'] for d in docs],
                            new_head=[d['adapted']['joint'] for d in docs],
                            issues=result['adapted']['issues'], action=result['http']['action'])
        print(key,summary[key],flush=True)
    write(dest/'index.json',summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ['cache', 'lang', 'samples']:
        parser.add_argument(name, type=Path)
    parser.add_argument('--out', type=Path, default=OUT)
    parser.add_argument('--pdf-only', action='store_true')
    args = parser.parse_args()
    if args.pdf_only:
        index = json.loads((args.out/'index.json').read_text())
        for row, raw in files(args.samples):
            if index[row['key']]['sha256'] != sha256(raw).hexdigest():
                raise ValueError('synthetic PDF hash mismatch')
    else:
        run(args.cache, args.lang, args.samples, args.out)
