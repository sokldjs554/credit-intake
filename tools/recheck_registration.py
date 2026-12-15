"""Recompute the user's ZIP, including the verified stage 17 and 18 inputs."""
from hashlib import sha256
import json
from rules import registration
from rules.intake_dates import parse_day
from tools.recheck_packet_review import ROOT, replay as reviews, replay_dates
from tools.check_registration import check_policy, scenarios, freeze, wire

DIR = ROOT/'records/19'


def verified_inputs():
    submitted = reviews()['rows']
    row = replay_dates()['rows'][0]
    assert submitted[0]['packet_id']=='F01' and not row['issues'] and submitted[0]['state']=='ready'
    fields = {k:parse_day(row['inputs'][k]).isoformat() for k in ('applied','closed','expires','end')}
    fields.update(requested_krw=str(row['request']),holder=row['inputs']['holder'])
    return dict(fields=fields,reviews=[{k:s[k] for k in ('packet_id','revision','state','issues')}
                                       for s in submitted])


def replay():
    inputs = verified_inputs()
    p = freeze('F01',inputs['fields'])
    user = vars(registration)
    report = dict(stage='registration-v1',synthetic=True,
                  source_sha256=sha256((ROOT/'rules/registration.py').read_bytes()).hexdigest(),
                  inputs_sha256=sha256(wire(inputs)).hexdigest(),
                  tests=check_policy(user,p),rows=scenarios(user,inputs['reviews'],p))
    assert report==json.loads((DIR/'submission.json').read_text())
    return report


if __name__=='__main__':
    r = replay()
    print('Reproduced',r['tests'],'checks and',len(r['rows']),'scenarios')
