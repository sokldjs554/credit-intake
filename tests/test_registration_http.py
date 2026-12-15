import json
import unittest
from serving.dispatch import event_for
from serving.registration_http import valid
from tools.recheck_registration import DIR, verified_inputs, freeze, replay
from tools.registration_trial import changed, evaluate


class RegistrationTests(unittest.TestCase):
    def test_uploaded_policy(self):
        report = replay()
        self.assertEqual((report['tests'],len(report['rows'])),(47,11))

    def test_loopback_trials(self):
        result = evaluate()
        self.assertEqual(result,json.loads((DIR/'http.json').read_text()))
        burst = result['burst']
        self.assertEqual((burst['posts'],burst['registration_ids'],burst['rows']),(8,1,1))
        self.assertEqual(burst['statuses'].count(201),1)
        self.assertEqual(burst['statuses'].count(200),7)

    def test_schema_and_digest(self):
        p = freeze('F01',verified_inputs()['fields'])
        self.assertTrue(valid(p))
        for update in [dict(requested_krw='0'),dict(requested_krw='10,000'),
                       dict(revision=True),dict(application_date='2025-02-29'),
                       dict(source_document_ids=['x']*5),dict(extra='not allowed')]:
            self.assertFalse(valid(changed(p,**update)))
        self.assertFalse(valid(dict(p,requested_krw='2')))

    def test_inconclusive_lookup_cannot_trigger_retry(self):
        for status, body in [(404,None),(404,{}),(404,{'code':'404','receipt':'mixed'}),
                             (503,None),(0,None),(403,None)]:
            self.assertEqual(event_for('GET',status,body),('lookup_error',None))
        self.assertEqual(event_for('GET',404,{'code':'404'}),('not_found',None))
