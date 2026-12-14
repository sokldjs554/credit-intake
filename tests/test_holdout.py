from pathlib import Path
from collections import Counter
from hashlib import sha256
import unittest
import json

root = Path(__file__).resolve().parents[1]/'records/08'


class PairedEvaluation(unittest.TestCase):
    def test_manifest(self):
        raw=(root/'manifest.json').read_bytes()
        result=json.loads((root/'results.json').read_bytes())
        self.assertEqual(sha256(raw).hexdigest(),result['manifest_sha256'])
        manifest=json.loads(raw)
        self.assertEqual(len({s for h in manifest['hashes'].values() for s in h.values()}),576)
        self.assertEqual(len({g[0]['company'] for g in manifest['packets']}),12)
        self.assertEqual(Counter(g[0]['family'] for g in manifest['packets']),{'A':6,'B':6})
        for entry in result['conditions'].values():
            true=[int(a['doc']!=b['doc']) for g in manifest['packets'] for a,b in zip(g,g[1:])]
            self.assertEqual([r[4] for r in entry['rows']],true)
            self.assertEqual(sum(true),60)
            self.assertEqual(Counter(r[5] for r in entry['rows']),{'same_type':12,'cross_type':48,'continue':72})
            for modes in entry['runs'].values():
                for run in modes.values():
                    self.assertEqual(len(run['logits']),132)
                    selection={tuple(p) for p in run['selected']}
                    self.assertEqual(len(selection),13)
                    for stage in ['before','review_simulation']:
                        errors=Counter()
                        failed=set()
                        for (p,i,_,_,t,k),z in zip(entry['rows'],run['logits']):
                            if stage!='before' and (p,i) in selection:continue
                            if (z>=0)!=t:
                                errors[k]+=1
                                failed.add(p)
                        self.assertEqual(run[stage]['missed_same'],errors['same_type'])
                        self.assertEqual(run[stage]['missed_cross'],errors['cross_type'])
                        self.assertEqual(run[stage]['false_splits'],errors['continue'])
                        self.assertEqual(run[stage]['exact_packets'],12-len(failed))
