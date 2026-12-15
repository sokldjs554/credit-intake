from unittest import TestCase
from hashlib import sha256
from pathlib import Path
import json
from collections import Counter
from extract import application_amount as app
from tools.check_amount import check_user

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'records/14/holdout'

class TestApplicationAmount(TestCase):
    def test_submitted_contract(self):
        self.assertEqual(check_user(vars(app)),24)

    def test_locked_inputs(self):
        plan=json.loads((OUT/'manifest.json').read_text())
        for k,v in plan['lock'].items():
            self.assertEqual(sha256((ROOT/k).read_bytes()).hexdigest(),v)
        previous=set(json.loads((OUT.parent/'recheck.json').read_text())['images'].values())
        digests=[s for d in plan['docs'] for s in d['hashes'].values()]
        self.assertEqual(len(set(digests)),48)
        self.assertFalse(previous.intersection(digests))

    def test_recompute_scores(self):
        trial=json.loads((OUT/'results.json').read_text())
        plan=json.loads((OUT/'manifest.json').read_text())['docs']
        for mode in ('text','clean','blur'):
            counts=Counter()
            self.assertEqual(len(trial[mode]['rows']),24)
            for d,r in zip(plan,trial[mode]['rows']):
                self.assertEqual((d['key'],d['expected']),(r['key'],r['expected']))
                val,ids,reason=app.select_amount(r['rows'],[1,1])
                self.assertEqual((val,ids,reason),(r['amount'],r['ids'],r['reason']))
                self.assertEqual(app.field_status(val,reason),r['status'])
                expected=d['expected']
                if expected is None:
                    counts['safe_hold' if val is None else 'unsafe_fill']+=1
                elif val==expected:counts['correct']+=1
                elif val is None:counts['missed']+=1
                else:counts['wrong']+=1
                counts['unsafe_ready']+=int(r['status']=='ready' and (val!=expected or not expected))
                counts['evidence_match']+=int(ids==[f"{d['key']}-{i}" for i,(label,_) in enumerate(d['fields'],1)
                                                    if label=='신청 금액'])
            self.assertEqual(dict(counts),trial[mode]['counts'])

    def test_block_ledger_without_application_label(self):
        prior=json.loads((OUT/'results.json').read_text())['regression']
        bad=[r for r in prior if r['condition']=='conflict']
        self.assertEqual(len(bad),4)
        for r in bad:
            self.assertEqual(app.select_amount(r['rows'],[1,1]),(None,[],'missing'))

    def test_blurred_ocr_loses_separator(self):
        # Preserve the failing OCR case for any follow-up gate.
        self.assertIsNone(app.parse_won('71,11 원'))
        self.assertEqual(app.parse_won('7111 원'),7111)
        row=next(r for r in json.loads((OUT/'results.json').read_text())['blur']['rows'] if r['key']=='K11')
        self.assertTrue(row['unsafe_ready'])
