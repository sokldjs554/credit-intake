"""Validate stage 15 submission, recompute scores and optionally repeat every OCR cell."""
import json,sys,tempfile
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
from tools import prepare_amount_review as prep
from tools.check_amount_review import check_user,evaluate
from tools.amount_forms import ROOT,ocr
from tools.amount_trial import draw
from extract.application_amount import parse_won
from extract import amount_review

R=ROOT/'records/15'
def recheck(folder=None):
    sub=json.loads((R/'submission.json').read_text())
    assert sha256(Path(amount_review.__file__).read_bytes()).hexdigest()==sub['source_sha256']
    assert set(sub['inputs'])=={'records/15/cells.json','extract/application_amount.py','records/14/holdout/results.json'}
    for path,digest in sub['inputs'].items():
        assert sha256((ROOT/path).read_bytes()).hexdigest()==digest
    data=json.loads((R/'cells.json').read_text())
    n=check_user(vars(amount_review),parse_won)
    assert n==sub['tests']==19
    results={k:evaluate(vars(amount_review),parse_won,data[k]) for k in ('development','regression')}
    assert json.loads(json.dumps(results))==sub['results']
    total=sum(len(t['cells']) for k in results for t in data[k])
    if folder:
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'records/15'
            out.mkdir(parents=True)
            with patch.object(prep,'ROOT',Path(tmp)):
                prep.main(folder)
            assert json.loads((out/'cells.json').read_text())==data
        docs=json.loads((ROOT/'records/14/holdout/manifest.json').read_text())['docs']
        trial=json.loads((ROOT/'records/14/holdout/results.json').read_text())
        for c in ('clean','blur'):
            for doc,row in zip(docs,trial[c]['rows']):
                im,_=draw(doc,c)
                for r in row['rows']:
                    if r['id'] in row['ids']:
                        assert ocr(im,r['value_box'],folder)==r['value']
    print('matched',total,'cells')
    return dict(source_sha256=sub['source_sha256'],inputs=sub['inputs'],tests=n,synthetic=True,
                matched_ocr_cells=total if folder else None,results=results)

if __name__=='__main__':
    record=recheck(Path(sys.argv[1]))
    (R/'recheck.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
