"""Recreate the exact image-only PDFs linked to the report."""
from pathlib import Path
import json
from hashlib import sha256
import sys
from tools.intake_trial import DIR,sample,TEST
from tools.number_trial import generated


def write(folder):
    folder.mkdir(parents=True,exist_ok=False)
    def add(case,data):
        if sha256(data).hexdigest()!=case['sha256']:
            raise ValueError('rendering changed: '+case['key'])
        path=folder/case['key']
        path.mkdir()
        (path/'input.pdf').write_bytes(data)
    dev=json.loads((DIR/'dev.json').read_text())
    add(dict(key='DEV',sha256=dev['sha256']),sample('normal'))
    for case,company in zip(json.loads((DIR/'manifest.json').read_text())['cases'],TEST,strict=True):
        add(case,sample(case['case'],company,1))
    for i,case in enumerate(json.loads((DIR/'number/manifest.json').read_text())['cases']):
        add(case,generated(i))


if __name__=='__main__':
    write(Path(sys.argv[1]))
