"""Verify submitted code, original title OCR, labels, decisions and counts on CPU."""
import json,sys
from hashlib import sha256
from pathlib import Path
from models import title_review
from tools.build_titles import pack
from tools.prepare_titles import pages, R, read, KOR
from tools.check_titles import check_user, evaluate

def main(folder):
    sub=json.loads((R/'13/submission.json').read_text())
    f=pack()
    assert sha256(Path(title_review.__file__).read_bytes()).hexdigest()==sub['source_sha256']
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    assert f['inputs']==sub['inputs'] and len(f['rows'])==10 and sub['stage']=='title-v1'
    originals=json.loads((R/'13/titles.json').read_text())['evidence']
    ocr={k:[read(im,s,folder) for s in [2,3]] for k,im in pages().items()}
    assert all(ocr[k]==v['views'] for k,v in originals.items())
    n=check_user(vars(title_review))
    assert n==sub['tests']
    results={k:evaluate(vars(title_review),f['rows'],k) for k in ('recorded','removed')}
    assert results==sub['results']
    assert len({row['key'] for row in f['rows']})==10
    for case in results.values():
        for method,counts in case['scores'].items():
            correct=wrong=held=false_accept=rejected=0
            for row in case['rows']:
                pred=row[method]
                assert pred in range(-1,5)
                if row['target']==-1:
                    if pred==-1:rejected+=1
                    else:false_accept+=1
                elif pred==-1:held+=1
                elif pred==row['target']:correct+=1
                else:wrong+=1
            assert counts==dict(correct=correct,wrong=wrong,held=held,false_accept=false_accept,rejected=rejected)
    report=dict(source_sha256=sub['source_sha256'],tests=n,inputs=f['inputs'],results=results,
                matched_ocr_views=sum(map(len,ocr.values())),same_rows_and_scores=True,synthetic=True)
    (R/'13/recheck.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print('All OCR views and all policy outputs matched.')

if __name__=='__main__':
    main(Path(sys.argv[1]))
