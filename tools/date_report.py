"""Build a local, self-contained viewer of recorded synthetic rule checks."""
import json
import sys
from pathlib import Path
from tools.recheck_dates import ROOT, DIR, evaluate, replay


def build(dest):
    trial = json.loads((DIR/'recheck.json').read_text())
    assert trial == evaluate()
    pairs = json.loads((ROOT/'records/16/submission.json').read_text())['rows']
    reference = {p['key']: {side: {k: v['value'] for k,v in fields.items()}
                            for side, fields in p['evidence'].items()}
                 for p in pairs if p['key'] in ('P01', 'P04')}
    data = dict(rows=trial['rows'], samples=replay()['rows'], reference=reference)
    source = (ROOT/'templates/date_report.html').read_text()
    dest.write_text(source.replace('/*RECORDS*/', json.dumps(data, ensure_ascii=False).replace('<',r'\u003c')))


if __name__ == '__main__':
    build(Path(sys.argv[1]))
