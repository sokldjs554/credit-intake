"""Standalone controls. Run in credit33-replay with the original 42 kit argument."""
import json, sys, unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

kit=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(kit/'stage42'))
import inputs as d
import compare43 as t
import pdf43
import start43
import memory43

class Controls(unittest.TestCase):
    def test_original(self):
        d.check_code()
        self.assertTrue(start43.replay.checked(kit))
        self.assertEqual(d.base.reference(Path('.'))['fresh']['n'],1179)

    def test_cannot_change_selection(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertFalse(d.job.lock(root,'x',{'n':43}))
            self.assertTrue(d.job.lock(root,'x',{'n':43}))
            with self.assertRaises(d.c.Stop):
                d.job.lock(root,'x',{'n':42})

    def test_hash(self):
        rule=dict(selection=d.SPLIT42,networks=['a','b'])
        with patch.object(d,'POLICY42',d.job.stable_digest(rule)):
            d.check_policy(rule,['a','b'])
            with self.assertRaises(d.c.Stop):
                d.check_policy(rule,['a','x'])
            with self.assertRaises(d.c.Stop):
                d.check_policy(dict(rule,weights=[]),['a','b'])

    def test_empty(self):
        self.assertEqual(d.next_group({},None,[[]],{}),[])
        self.assertIsNone(t.eval_group({},[],{}))

    def test_extra(self):
        labels={str(i):i for i in range(800)}
        order=lambda k:d.r.hashlib.sha256(d.s.SEED+k.encode()).digest()
        prior=[(k,) for k in sorted(labels,key=order)[:256]]
        with patch.object(d.quality,'candidate',return_value=(None,[],0)):
            rows=d.next_group(labels,lambda _:b'x',[prior],{})
        self.assertEqual([r[0] for r in rows],sorted(labels,key=order)[256:768])

    def test_hold_all(self):
        gate=[(.99,True,False)]*45
        rule,report=t.fit({'cut':.5},gate,gate)
        self.assertIsNone(rule['cut'])
        self.assertFalse(report['fixed']['limits_met'])
        self.assertIsNone(report['fixed']['risk'])

    def test_exact_limit(self):
        trial=[(.99,True,True)]*144+[(.99,True,False)]+[(.02,True,False)]*55
        rule,report=t.fit({'cut':.5},trial,trial)
        self.assertTrue(report['fixed']['limits_met'])
        self.assertEqual(report['fixed']['wrong'],1)
        self.assertEqual(report['fixed']['hold'],55)

    def test_cut(self):
        self.assertFalse(t.accept(.8,True,.8))
        self.assertFalse(t.accept(1,False,.1))
        self.assertFalse(t.accept(.98,True,None))
        self.assertTrue(t.accept(.80001,True,.8))

    def test_bad_trial(self):
        rows=[(.99,True,True)]*55+[(.01,True,False)]*45
        with patch.object(d.st.lr,'fit',return_value=t.np.array([0.,-1.])):
            rule,info=t.fit({'cut':.5},rows,rows)
        self.assertFalse(info['adopt_calibration'])
        self.assertIsNone(rule['weights'])

    def test_gate_protects(self):
        pred=d.st.ocr.Prediction('012345',.9,2,'fixed_after_two',2,('012345',)*2)
        for cut,expected in [(None,'needs_review'),(.8,'ready')]:
            row=dict(value='012345',id='row',crosscheck={'status':'agree'})
            result=dict(adapted=dict(state='ready',fields={'foo':1},issues=[]),docs=[dict(rows=[row])])
            reader=SimpleNamespace(prediction=lambda _:pred,logits=[])
            pdf43.apply_gate(result,reader,dict(weights=None,old={'chosen':'raw'},cut=cut))
            self.assertEqual(result['adapted']['state'],expected)
            if cut is None:
                self.assertEqual(row['value'],'')
                self.assertFalse(result['adapted']['fields'])

    def test_pdf_logit_consistency(self):
        obj=pdf43.Capture(None)
        obj.logits.append(t.torch.zeros((40,11)))
        with self.assertRaises(d.c.Stop):
            obj.prediction(dict(views=['10'],candidate='10'))

    def test_memory(self):
        x=memory43.memory()
        self.assertGreaterEqual(x['peak'],x['rss'])
        self.assertGreater(x['rss'],0)

    def test_memory_refuse_other_model(self):
        with self.assertRaises(ValueError):
            memory43.measure(Path(__file__),'bad')

if __name__=='__main__':
    unittest.main()
