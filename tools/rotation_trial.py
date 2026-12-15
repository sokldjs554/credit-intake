"""Same template, new fictional entries, paired raw/aligned numeric OCR."""
import argparse
import json
from pathlib import Path

from PIL import Image
import pymupdf as pdf

from serving.application_cells import REGIONS, read_application
from serving.form_rotation import straighten
from tools.application_rehearsal import ROOT, fill, render, summarize, transform
from tools.finance_trial import load_pdf


def run(folder, download):
    base = ROOT/'records/26'
    plan = json.loads((base/'rotation-plan.json').read_text())
    spec = json.loads((base/'plan.json').read_text())[plan['fixture']]
    with pdf.open(stream=load_pdf(folder, spec, download), filetype='pdf') as doc:
        blank = render(doc, 1)
    report = []
    for degrees in plan['angles']:
        rows = []
        for i, truth in enumerate(plan['cases']):
            page = fill(blank, truth).rotate(degrees, resample=Image.Resampling.BICUBIC, fillcolor=255)
            scan = transform(page, 'scan')
            fixed, angle = straighten(scan)
            before = read_application(scan)['fields']
            after = read_application(fixed)['fields'] if angle else before
            fields = {k: dict(expected=v, before=before[k]['agreed'], after=after[k]['agreed'],
                              reason=after[k]['reason'])
                      for k, v in zip(REGIONS, truth, strict=True)}
            rows.append(dict(case=i+1, correction=angle, fields=fields))
        summary = {m: summarize(rows, m) for m in ('before', 'after')}
        print(degrees, summary, flush=True)
        report.append(dict(degrees=degrees, rows=rows, summary=summary))
    return dict(eligible_for_registration=False, synthetic=True, trials=report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    args.out.write_text(json.dumps(run(args.folder, args.download), indent=2)+'\n')
