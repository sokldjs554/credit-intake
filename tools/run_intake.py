"""Replay one of the frozen synthetic PDFs with real CPU inference and a local ledger."""
import argparse
import json
from pathlib import Path
from hashlib import sha256
from time import perf_counter
from serving.numeric_review import reread
from tools.intake_trial import DIR, Pipeline,send_mock,STAMP


def run(cache,folder,pdf,dest):
    raw=pdf.read_bytes()
    h=sha256(raw).hexdigest()
    cases={item['sha256']:item['key'] for root in [DIR,DIR/'number']
           for item in json.loads((root/'manifest.json').read_text())['cases']}
    cases[json.loads((DIR/'dev.json').read_text())['sha256']]='DEV'
    if h not in cases:
        raise ValueError('Only the supplied synthetic PDFs are supported.')
    dest.mkdir(parents=True,exist_ok=False)
    pipe=Pipeline(cache,folder,DIR/'heads.json')
    start=perf_counter()
    original,parts=pipe.analyze(raw,STAMP)
    result=reread(raw,original)
    result['previous']=original['adapted']
    result['http']=send_mock(result)
    result['timing_ms']['through_mock']=round((perf_counter()-start)*1000,2)
    for i,part in enumerate(parts,1):
        (dest/f'doc-{i}.pdf').write_bytes(part)
    (dest/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(cases[h],len(parts),'개 문서',result['adapted']['state'],result['adapted']['issues'])
    print('기존 기업번호',original['adapted']['fields'].get('number'))
    print('숫자 전용 판독',result['adapted']['fields'].get('number'))
    print('모의 전산',result['http'])
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('model_cache','tessdata','sample_pdf','new_output'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    run(*vars(args).values())
