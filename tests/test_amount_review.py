from hashlib import sha256
import json
from unittest import TestCase
from tools.review_trial import ROOT,OUT
from tools.recheck_amount_review import recheck
from tools.check_amount_review import check_user
from extract import amount_review
from extract.application_amount import parse_won

class TestReview(TestCase):
    def test_contract(self):
        self.assertEqual(check_user(vars(amount_review),parse_won),19)

    def test_original_failure(self):
        rows=recheck()['results']['regression']['rows']
        k=next(r for r in rows if r['key']=='K11' and r['condition']=='blur')
        self.assertEqual(k['methods']['ocr'],(7111,'ready'))
        self.assertEqual(k['methods']['ink'],(None,'ink'))

    def test_lock(self):
        plan=json.loads((OUT/'manifest.json').read_text())
        for k,v in plan['lock'].items():
            self.assertEqual(sha256((ROOT/k).read_bytes()).hexdigest(),v)
        self.assertEqual(len({x['key'] for x in plan['items']}),40)
        self.assertEqual(len({h for x in plan['items'] for h in x['hashes'].values()}),80)

    def test_frozen_scores(self):
        result=json.loads((OUT/'results.json').read_text())
        self.assertEqual(result['manifest'],sha256((OUT/'manifest.json').read_bytes()).hexdigest())
        targets={d['key']:d['expected'] for d in json.loads((OUT/'manifest.json').read_text())['items']}
        for mode,methods in result['summary'].items():
            rows=[r for r in result['rows'] if r['condition']==mode]
            self.assertEqual(len(rows),40)
            self.assertEqual({r['key']:r['target'] for r in rows},targets)
            for m,c in methods.items():
                counts=dict.fromkeys(['correct','unsafe','held_positive','held_other'],0)
                for r in rows:
                    v=r['methods'][m][0]
                    if v is None:
                        field='held_positive' if (r['target'] or 0)>0 else 'held_other'
                    else:
                        self.assertEqual(v,r['initial'])
                        field='correct' if v==r['target'] and v>0 else 'unsafe'
                    counts[field]+=1
                self.assertEqual(c,counts)
