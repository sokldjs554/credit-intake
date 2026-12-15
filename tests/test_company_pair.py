import json
import unittest
from hashlib import sha256
from contextlib import redirect_stdout
from io import StringIO
from tools.company_trial import ROOT, OUT, counts, user
from tools.recheck_company import recheck


class PairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = json.loads((OUT/'results.json').read_text())
        cls.raw = (OUT/'manifest.json').read_bytes()
        cls.manifest = json.loads(cls.raw)

    def test_submitted_contract_and_refs(self):
        with redirect_stdout(StringIO()):
            report = recheck()
        self.assertEqual(report['evidence_count'], 73)
        self.assertEqual(report['counts'], dict(valid_match=4, unsafe_match=0,
                                                 unnecessary_hold=0, correct_hold=8))

    def test_locked_holdout(self):
        self.assertEqual(self.result['manifest_sha256'], sha256(self.raw).hexdigest())
        for path, digest in self.manifest['lock'].items():
            self.assertEqual(sha256((ROOT/path).read_bytes()).hexdigest(), digest)
        docs = self.manifest['docs']
        self.assertEqual(len({d['truth'][0] for d in docs}), 24)
        self.assertEqual(len({v for d in docs for v in d['images'].values()}), 72)

    def test_all_modes_replay(self):
        for mode in self.result['modes'].values():
            rows = mode['rows']
            self.assertEqual(len(rows), 24)
            for d, r in zip(self.manifest['docs'], rows):
                self.assertEqual((d['key'],d['expected']), (r['key'],r['expected']))
                pg = d['app_page']
                self.assertEqual(user.compare(r['rows'],[pg,pg],[3-pg,3-pg],d['revision']),
                                 (r['three'], r['checks']))
                ev = [[user.extract_field(r['rows'],[p,p],d['revision'],f)
                       for f in user.FIELDS] for p in (pg,3-pg)]
                self.assertEqual(json.loads(json.dumps(ev)), r['evidence'])
                values = [[x[0] for x in doc] for doc in ev]
                self.assertEqual(r['number'], values[0][0] is not None and values[0][0]==values[1][0])
                self.assertEqual(r['wrong_values_in_valid_match'],
                                 r['three'] and d['expected'] and any(v!=d['truth'] for v in values))
            for k in ('number','three'):
                self.assertEqual(counts(rows,k), mode['summary'][k])
            self.assertEqual(sum(r['wrong_values_in_valid_match'] for r in rows),
                             mode['summary']['wrong_values_in_valid_match'])

    def test_wrong_but_equal_and_lost_label(self):
        clean = self.result['modes']['clean']['rows']
        self.assertTrue(clean[0]['wrong_values_in_valid_match'])
        self.assertEqual(clean[12]['evidence'][1][1], [None, [], 'missing'])
        self.assertEqual(clean[12]['rows'][5]['label'], '상이')
        self.assertFalse(self.result['improved'])
        self.assertFalse(any(r['three'] for r in self.result['modes']['blur']['rows']))
