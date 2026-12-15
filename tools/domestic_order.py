"""Post-hoc order sensitivity of page-independent title detectors, no new documents."""
import argparse
import json
from pathlib import Path

import pymupdf as pdf

from serving.domestic import form_headers
from tools.domestic_trial import manifest, packet_score
from tools.finance_trial import load_pdf


def rotate(folder, saved):
    prior = json.loads(saved.read_text())['forms']['packets']
    result = []
    for packet, group in zip(prior, (g for g in manifest('forms') if g['split']=='eval'), strict=True):
        docs = group['documents']
        if packet['keys'] != [r['key'] for r in docs]:
            raise ValueError('packet changed')
        for offset in range(len(docs)):
            order = docs[offset:] + docs[:offset]
            truth = []
            with pdf.open() as merged:
                for row in order:
                    with pdf.open(stream=load_pdf(folder, row, False), filetype='pdf') as d:
                        truth.append((len(merged)+1, len(merged)+len(d), row['kind']))
                        merged.insert_pdf(d)
                pred = form_headers(merged)
            modes = ('ocr', 'native', 'fused')
            cut = packet['truth'][offset][0]-1
            for mode in modes:
                cached = packet['predictions'][mode]
                if cached[cut:]+cached[:cut] != pred[mode]:
                    raise ValueError('order affected per-page inference')
            result.append(dict(keys=[r['key'] for r in order], offset=offset,
                               scores={mode: packet_score(pred[mode], truth) for mode in modes}))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for k in ('folder', 'saved', 'out'):
        parser.add_argument(k, type=Path)
    args = parser.parse_args()
    rows = rotate(args.folder, args.saved)
    args.out.write_text(json.dumps(rows, indent=2)+'\n')
    for m in ('native', 'ocr', 'fused'):
        print(m, [sum(r['scores'][m]['exact'] for r in rows if r['offset']==i) for i in range(4)])
