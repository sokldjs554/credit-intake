"""Generate a portable, offline review trace from verified SQLite snapshots."""
import json
import sys
from pathlib import Path
from tools.recheck_packet_review import ROOT, DIR, evaluate


def build(dest):
    result = json.loads((DIR/'recheck.json').read_text())
    assert result==evaluate()
    samples = json.loads((ROOT/'records/17/submission.json').read_text())['rows']
    data = dict(history=result['history'], dates=[x['inputs']['expires'] for x in samples[:2]])
    template = (ROOT/'templates/packet_report.html').read_text()
    dest.write_text(template.replace('/*TRACE*/',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c')))


if __name__=='__main__':
    build(Path(sys.argv[1]))
