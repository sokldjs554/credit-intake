import copy,json,unittest
from pathlib import Path
import torch
from models import document
from tools.build_document import pack
from tools.check_document import check_user
from tools.recheck_document import audit

class TestDocument(unittest.TestCase):
    def setUp(self):
        self.data=pack()
        self.r=json.loads((Path(__file__).resolve().parents[1]/'records/12/submission.json').read_text())

    def test_update_and_pooling(self):
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(14)
            check_user(vars(document))

    def test_unique_documents(self):
        docs=audit(self.r,self.data)['recorded']['by_document']
        self.assertEqual(len(docs),7)
        self.assertEqual([k for k,d in docs.items() if any(r['status']=='held' for r in d['outcomes'])],['r2B'])
        self.assertEqual(len(docs['r2B']['outcomes']),5)

    def test_reject_modified_results(self):
        for key in ('score','boundary','held','unknown'):
            r=copy.deepcopy(self.r)
            rec=r['conditions']['recorded']
            if key=='score':
                rec['rows'][0]['predictions'][0]['probability'][1]=float('nan')
            elif key=='boundary':
                rec['rows'][0]['predictions'][0]['span']=[1,2]
            elif key=='held':
                rec['counts']['held']=0
            else:
                r['unsupported']['accepted']=0
            with self.assertRaises(ValueError):
                audit(r,self.data)

    def test_missing_is_not_classification(self):
        c=audit(self.r,self.data)['missing']['counts']
        self.assertEqual((c['broken'],c['wrong'],c['unmatched_outputs']),(26,0,5))
