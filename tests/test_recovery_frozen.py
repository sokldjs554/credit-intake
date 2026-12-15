from collections import Counter
from pathlib import Path
from hashlib import sha256
from statistics import mean
import json
import unittest

BASE=Path(__file__).resolve().parents[1]/'records'


class RecoveryTest(unittest.TestCase):
    def test_holdout_pairing_and_scores(self):
        data=json.loads((BASE/'10/results.json').read_text())
        raw=(BASE/'10/manifest.json').read_bytes()
        self.assertEqual(data['manifest'],sha256(raw).hexdigest())
        self.assertEqual(data['heads'],json.loads((BASE/'09/recheck.json').read_text())['head_sha256'])
        groups=json.loads(raw)['packets']
        self.assertEqual(len({g[0]['company'] for g in groups}),18)
        self.assertEqual(Counter(g[0]['family'] for g in groups),{'C':6,'D':6,'E':6})
        self.assertEqual(sum(map(len,groups)),216)
        true=[(a['packet'],b['pos'],a['key'],b['key'],int(a['doc']!=b['doc'])) for g in groups for a,b in zip(g,g[1:])]
        self.assertEqual(set(data['conditions']),{'clean','absent','blur','mixed','moved'})
        for condition,entry in data['conditions'].items():
            rows=entry['rows']
            self.assertEqual([tuple(r[:5]) for r in rows],true)
            self.assertEqual(Counter(r[-1] for r in rows),{'continue':108,'same_type':18,'cross_type':72})
            for evidence in entry['ocr'].values():
                self.assertEqual(sum(evidence['counts'].values()),216)
            for mode,avg in entry['means'].items():
                for name in ['before','review']:
                    metrics=[]
                    for seed in ['14','37','83']:
                        r=entry['runs'][seed][mode]
                        z=r['logits']
                        chosen=sorted(range(198),key=lambda i:(abs(z[i]),rows[i][0],rows[i][1]))[:19]
                        self.assertEqual(r['selected'],[rows[i][:2] for i in chosen])
                        fail=Counter()
                        bad=set()
                        for i,(p,_,_,_,truth,label) in enumerate(rows):
                            if name=='review' and i in chosen:continue
                            if (z[i]>=0)!=truth:
                                fail[label]+=1
                                bad.add(p)
                        values=r[name]['metrics']
                        self.assertEqual([values[k] for k in ['missed_same','missed_cross','false_splits','exact_packets']],
                                         [fail['same_type'],fail['cross_type'],fail['continue'],18-len(bad)])
                        self.assertEqual({k for k,v in r[name]['exact'].items() if not v},bad)
                        metrics.append(values)
                    for key,value in avg[name].items():
                        self.assertAlmostEqual(mean(v[key] for v in metrics),value)
