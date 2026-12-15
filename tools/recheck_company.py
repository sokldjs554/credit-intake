"""Verify submitted stage 16 checks, rows, original images and complete OCR evidence."""
import json,sys
from hashlib import sha256
from pathlib import Path
from extract import company_pair
from tools.identity_forms import ROOT,generate,render,pair
from tools.check_company_pair import check_user,evaluate

R=ROOT/'records/16'
def recheck(folder=None):
    submission=json.loads((R/'submission.json').read_text())
    assert sha256(Path(company_pair.__file__).read_bytes()).hexdigest()==submission['source_sha256']
    raw=(R/'pairs.json').read_bytes()
    assert sha256(raw).hexdigest()==submission['inputs_sha256']
    data=json.loads(raw)
    if folder:
        assert generate(folder)==data
    n=check_user(vars(company_pair))
    assert n==submission['tests']==23
    result=evaluate(vars(company_pair),data)
    assert all(submission[k]==v for k,v in result.items())
    pages={}
    evidence_count=0
    for i,(case,row) in enumerate(zip(data['cases'],result['rows'])):
        assert case['expected_match']==row['passed']
        for pg,fields in enumerate(pair(i),1):
            im,_=render(case['key'],pg,fields)
            pages[f"{case['key']}-{pg}"]=sha256(im.tobytes()).hexdigest()
        for side,fields in row['evidence'].items():
            lo,hi=case[side]
            for e in fields.values():
                for ref in e['refs']:
                    assert lo<=ref['page']<=hi and ref['revision']==case['revision']
                    evidence_count+=1
    result.update(synthetic=True,source_sha256=submission['source_sha256'],inputs_sha256=submission['inputs_sha256'],
                  tests=n,images=pages,ocr_repeated=bool(folder),evidence_count=evidence_count)
    print('Verified',len(pages),'pages',evidence_count,'references')
    return result

if __name__=='__main__':
    result=recheck(Path(sys.argv[1]))
    (R/'recheck.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
