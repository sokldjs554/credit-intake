"""Check the recorded 44 Windows regression. Optionally compare a private 43.1 report."""
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[1]
FP32 = '765493bcb5ca34f43d48083eb487c63c2622ad075f88e3389ebff1e528f71023'
PAGES = {'H07': [1, 4, 5, 10], 'H02': [1, 6, 7, 12]}
FAULTS = set(('one_conflict empty wrong_page wrong_label base_split cnn_split changed_payload '
              'old_revision missing_number duplicate_number prior_hold fake_quarantine').split())


def check(ok, label):
    if not ok:
        raise ValueError(label)


def index(rows):
    result = {(x['key'], x['repeat']): x for x in rows}
    keys = {(k, i) for k in ('H07','H02','H06','N05') for i in (1, 2)}
    check(len(rows) == len(keys) and result.keys() == keys, 'cases')
    return result


def audit(report, previous=None):
    check(report['version']=='44.0' and report['runtime']['os']=='win32'
          and report['model_sha256']==FP32 and report['surrogate'] is False, 'model')
    check(report['synthetic_only'] is True and report['auto_registration'] is False
          and report['receiver']=='temporary-loopback', 'scope')
    files = [ROOT/'stage44'/name for name in ('run44.py','proof44.py','controls44.py','report44.py')]
    files.append(ROOT/'pdf421/paired.py')
    check(report['source']=={p.name:sha256(p.read_bytes()).hexdigest() for p in files}, 'source')
    rows = index(report['rows'])
    if previous is not None:
        check(previous['version']=='43.1' and previous['cut'] is None and
              previous['conversion']['files']['fp32']['sha256']==FP32, 'prior model')
        old = index(previous['pdf']['fp32']['rows'])
        for pair, row in rows.items():
            for field in ('initial','quarantined','issues','rows','passed','state','split','classes','exact'):
                alias = dict(state='after',split='split_match',classes='classes_match',exact='fields_match')
                check(row['baseline'][field]==old[pair][alias.get(field,field)], '43.1 replay')
    for (key,_), row in rows.items():
        a,b = row['baseline'],row['packet']
        proof=b['proof']
        register = key in PAGES
        check(a['state']=='needs_review' and a['rows']==0 and a['passed'] is (not register), 'baseline')
        check(b['initial']==a['initial'] and b['initial']==('ready' if key=='H07' else 'needs_review'),
              'initial decision')
        check(b['quarantined'] is (key=='H02') and b['split'] is True, 'split or quarantine')
        check(b['state']==('ready' if register else 'needs_review') and proof['eligible'] is register
              and b['rows']==int(register) and b['repeat_ok'] is register, 'registration')
        if register:
            expected = [dict(kind=k,page=p,status='ok') for k,p in zip((0,1,2,4),PAGES[key])]
            check(proof['evidence']==expected and not proof['reasons'] and not b['issues']
                  and b['exact'] is True and b['classes'] is True, 'evidence')
        elif key=='H06':
            check('footer' in b['issues'] and not proof['evidence'], 'footer hold')
        else:
            check('field:company' in b['issues'] and b['classes'] is True and
                  any(s.startswith('numeric:') for s in b['issues']), 'company hold')
        check(b['passed'] is True, 'decision')
        if key=='H07':
            controls=row['controls']
            check(controls['blocked']==dict.fromkeys(FAULTS,True), 'negative controls')
            check(controls['common_error_undetected'] is True, 'known blind spot')
        check(all(row['analysis_ms']>0 and row['analysis_ms']<=x['total_ms']
                  and math.isfinite(x['total_ms']) for x in (a,b)), 'timing')
    for mode in ('baseline','packet'):
        parts=[x[mode] for x in rows.values()]
        expected=dict(passed=sum(x['passed'] for x in parts),held=sum(x['state']=='needs_review' for x in parts),
                      writes=sum(x['rows'] for x in parts),wrong_writes=sum(x['rows'] for x in parts if not x['passed']),
                      median_ms=median(x['total_ms'] for x in parts))
        check(report['summary'][mode]==expected, 'summary')
    check(report['controls_pass'] is True and report['regression_pass'] is True, 'overall')
    return report['summary']


if __name__=='__main__':
    current=json.loads((ROOT/'records/44/windows.json').read_bytes())
    prior=json.loads(Path(sys.argv[1]).read_bytes()) if len(sys.argv)>1 else None
    print(json.dumps(audit(current,prior),indent=2))
