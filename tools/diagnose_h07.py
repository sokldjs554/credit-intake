"""Retrospective H07 replay, excluded from the independent follow-up."""
import json
from pathlib import Path
import sys
from tools.intake_trial import DIR,send_mock,grade
from serving.numeric_review import reread


def diagnose(path):
    report=json.loads((DIR/'results.json').read_text())
    spec=next(x for x in json.loads((DIR/'manifest.json').read_text())['cases'] if x['key']=='H07')
    old=next(x['result'] for x in report['records'] if x['key']=='H07')
    result=reread(path.read_bytes(),old)
    result['http']=send_mock(result)
    assert grade(spec,result,'adapted')['correct_ready']==1
    return result


if __name__=='__main__':
    data=diagnose(Path(sys.argv[1]))
    print(data['adapted']['fields'],data['http'])
    (DIR/'h07_replay.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
