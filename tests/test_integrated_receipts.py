import json
import unittest
from hashlib import sha256
from statistics import median
from tools.intake_trial import DIR,ROOT,grade
from serving.intake import payload
from serving.numeric_review import accept,reread
from serving.registration_http import valid


class IntegratedTests(unittest.TestCase):
    def test_id_guard(self):
        self.assertTrue(accept(6,'001203','001203'))
        for args in [(5,'001203','001203'),(6,'001203','001208'),(6,'12345','12345'),
                     (6,'００１２０３','００１２０３'),(6,'','')]:
            self.assertFalse(accept(*args))

    def test_linked_original(self):
        replay=json.loads((DIR/'h07_replay.json').read_text())
        old=json.loads((DIR/'results.json').read_text())['records'][6]['result']
        self.assertEqual(old['sha256'],replay['sha256'])
        self.assertEqual(old['adapted']['fields']['number'],'331207')
        self.assertEqual(replay['adapted']['fields']['number'],'831207')
        with self.assertRaises(ValueError):
            reread(b'not the source',old)

    def test_evaluation_contracts(self):
        seen=set(json.loads((DIR/'training.json').read_text())['training_pdfs'])
        numbers=set()
        for folder,key in [(DIR,'adapted'),(DIR/'number','digits')]:
            raw=(folder/'manifest.json').read_bytes()
            spec=json.loads(raw)
            for path,h in spec['files'].items():
                self.assertEqual(sha256((ROOT/path).read_bytes()).hexdigest(),h)
            data=json.loads((folder/'results.json').read_text())
            self.assertEqual(data['manifest'],sha256(raw).hexdigest())
            self.assertEqual(len(data['records']),8)
            for s,r in zip(spec['cases'],data['records'],strict=True):
                result=r['result']
                self.assertEqual(s['sha256'],result['sha256'])
                self.assertNotIn(s['sha256'],seen)
                self.assertNotIn(s['number'],numbers)
                seen.add(s['sha256'])
                numbers.add(s['number'])
                self.assertEqual(len(r['times']),2)
                for metric,v in grade(s,result,'adapted').items():
                    self.assertEqual(r['score'][key][metric],v)
                if result['adapted']['state']=='ready':
                    self.assertTrue(valid(payload(result)))
                    self.assertEqual(result['http']['action'],'registered')
                    self.assertEqual(result['http']['posts'],1)
                    self.assertEqual(result['http']['gets'],1)
                    self.assertEqual(result['http']['rows'],1)
                else:
                    self.assertEqual(result['http']['posts'],0)
                    with self.assertRaises(ValueError):
                        payload(result)
            for method,summary in data['summary'].items():
                for metric,num in summary.items():
                    actual=(median(t[metric] for r in data['records'] for t in r['times'])
                            if method=='median_ms' else sum(r['score'][method][metric] for r in data['records']))
                    self.assertEqual(actual,num)
