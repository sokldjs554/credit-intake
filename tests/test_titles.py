import json
from hashlib import sha256
from pathlib import Path
from unittest import TestCase
from models import title_review
from tools.check_titles import check_user

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'records/13/holdout'

class TestTitleDecisions(TestCase):
    def test_contract(self):
        self.assertEqual(check_user(vars(title_review)),23)

    def test_freeze(self):
        result=json.loads((OUT/'results.json').read_text())
        self.assertEqual(sha256((OUT/'lock.json').read_bytes()).hexdigest(),result['lock_sha256'])
        for k,h in json.loads((OUT/'lock.json').read_text()).items():
            self.assertEqual(sha256((ROOT/k).read_bytes()).hexdigest(),h,k)

    def test_every_row(self):
        test=json.loads((OUT/'results.json').read_text())
        docs={d['id']:d for d in json.loads((OUT/'manifest.json').read_text())['documents']}
        self.assertEqual((len(docs),len(test['rows'])),(48,192))
        for cond,block in test['summary'].items():
            rows=[r for r in test['rows'] if r['condition']==cond]
            self.assertEqual(set(docs),{r['doc'] for r in rows})
            for r in rows:
                self.assertEqual(r['target'],-1 if cond=='conflict' else docs[r['doc']]['expected'])
                p=r['probability']
                self.assertAlmostEqual(sum(p),1,places=5)
                texts=[v['text'] for v in r['views']]
                self.assertEqual(r['model'],p.index(max(p)) if max(p)>=.8 else -1)
                self.assertEqual((r['title'],r['title_reason']),title_review.title_vote(texts))
                self.assertEqual((r['joint'],r['reason']),title_review.review(p,texts))
            for method,score in block.items():
                counts=dict.fromkeys(['correct','wrong','held','false_accept','rejected'],0)
                for r in rows:
                    answer=r[method]
                    if r['target']==-1:
                        counts['rejected' if answer==-1 else 'false_accept']+=1
                    elif answer==-1:counts['held']+=1
                    elif answer!=r['target']:counts['wrong']+=1
                    else:counts['correct']+=1
                self.assertEqual(score,counts)
