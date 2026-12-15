"""Bundle the recorded registration calls as one self-contained file."""
import json
from hashlib import sha256
from pathlib import Path
import sys
from tools.recheck_registration import DIR, ROOT


def build(dest):
    trace = json.loads((DIR/'http.json').read_text())
    assert trace['submission_sha256']==sha256((DIR/'submission.json').read_bytes()).hexdigest()
    page = (ROOT/'templates/registration_report.html').read_text()
    dest.write_text(page.replace('/*DATA*/',json.dumps(trace).replace('<',r'\u003c')))


if __name__=='__main__':
    build(Path(sys.argv[1]))
