"""Compare directly against rendered development crops, including every evidence box."""
from hashlib import sha256
from pathlib import Path
import json, sys
from collections import Counter
from tools.amount_forms import CASES, DIR, draw_case, ocr, KOR
from tools.check_amount import check_user, evaluate
from extract import application_amount as student

REASONS=['matched','matched','matched','unreadable','conflict','missing',
         'matched','unreadable','matched','unreadable','unreadable','matched']

def check(folder):
    src=Path(student.__file__).read_bytes()
    sub=json.loads((DIR/'submission.json').read_text())
    data=(DIR/'ocr.json').read_bytes()
    assert sha256(src).hexdigest()==sub['source_sha256']
    assert sha256(data).hexdigest()==sub['ocr_sha256']
    assert sha256((folder/'kor.traineddata').read_bytes()).hexdigest()==KOR
    tests=check_user(vars(student))
    assert tests==sub['tests']==24
    cases=json.loads(data)['cases']
    assert len(cases)==len(CASES)==len(sub['rows'])==len(REASONS)
    images={}
    for (key,lines,target),case,row,reason in zip(CASES,cases,sub['rows'],REASONS):
        assert key==case['key']==row['key'] and case['span']==[1,1]
        assert target==case['expected']==row['expected']==row['amount']
        assert row['reason']==reason
        assert row['status']==('review' if target is None else 'nonpositive' if target==0 else 'ready')
        fresh=[]
        for pg,fields in [(1,lines),(2,[('신청금액','91,000,000 원')])]:
            im,boxes=draw_case(key,fields,pg)
            images[f'{key}-{pg}']=sha256(im.tobytes()).hexdigest()
            for j,(label,value) in enumerate(boxes,1):
                fresh.append(dict(id=f'{key}-{pg}-{j}',page=pg,label=ocr(im,label,folder),
                                   value=ocr(im,value,folder),label_box=label,value_box=value))
        assert fresh==case['rows']
        assert row['evidence']==[fresh[i] for i,(label,_) in enumerate(lines)
                                 if ''.join(label.split())=='신청금액']
    local=evaluate(vars(student),cases)
    assert all(sub[k]==v for k,v in local.items())
    local.update(images=images,ocr_sha256=sub['ocr_sha256'],tests=tests,source_sha256=sub['source_sha256'],
                 synthetic=True,ocr_rows=sum(len(c['rows']) for c in cases),
                 statuses=Counter(r['status'] for r in local['rows']),
                 reasons=Counter(r['reason'] for r in local['rows']))
    (DIR/'recheck.json').write_text(json.dumps(local,indent=2,ensure_ascii=False)+'\n')
    print(len(images),local['ocr_rows'],local['statuses'],local['reasons'])

if __name__=='__main__':
    check(Path(sys.argv[1]))
