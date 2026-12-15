"""Verify the submitted regression tests and the expected mutation failures."""
from pathlib import Path
from hashlib import sha256
import json
from tools.check_policy_tests import check_suite, CHANGES
from tools.recheck_registration import replay

ROOT=Path(__file__).resolve().parents[1]


def verify():
    submitted=json.loads((ROOT/'records/20/submission.json').read_text())
    sources={k:(ROOT/k).read_text() for k in ('rules/registration.py','tools/check_registration.py',
                                               'tools/registration_examples.py')}
    code=(ROOT/'tests/test_registration_policy.py').read_bytes()
    hashes={k:sha256(v.encode()).hexdigest() for k,v in sources.items()}
    assert hashes['rules/registration.py']==replay()['source_sha256']
    assert submitted['dependencies']==hashes
    assert sha256(code).hexdigest()==submitted['source_sha256']
    assert submitted['engine']=='pytest'
    groups=check_suite(code,sources,'pytest')
    assert groups==submitted['groups']
    assert all(groups[key][target]=='AssertionError' for key,(target,_) in CHANGES.items())
    return groups


if __name__=='__main__':
    verify()
