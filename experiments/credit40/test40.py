import unittest, json, tempfile, hashlib
from pathlib import Path
from unittest.mock import patch
import numpy as np, torch
import engine40 as eng
from vit40 import StripViT
import policy37 as op
import policy38 as a
import risk40 as risk
import run40
import score40
from stage36 import c
from practice import check

def pred(t,q=.9):
    return op.Prediction(t,q,2,'same',2,(t,t))
class Compare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
    def test_tokens(self):
        net=StripViT().eval()
        for n in [1,3]:
            x=torch.rand(n,1,32,160)
            self.assertEqual(tuple(net.patch(x).shape),(n,96,1,40))
            self.assertEqual(tuple(net(x).shape),(n,40,11))
    def test_learned(self):
        net=StripViT()
        opt=eng.make_optimizer(net)
        pars=[id(p) for g in opt.param_groups for p in g['params']]
        self.assertEqual(len(pars),len(set(pars)))
        self.assertEqual(set(pars),{id(p) for p in net.parameters()})
        net(torch.rand(1,1,32,160)).square().mean().backward()
        for v in [net.pos,net.patch.weight,net.blocks[0].self_attn.in_proj_weight]:
            self.assertGreater(v.grad.abs().sum().item(),0)
    def test_digest(self):
        info=json.loads((run40.D/'pretrain40.json').read_text())
        for k,v in [('strip.pt','sha'),('print37.pt','teacher')]:
            self.assertEqual(hashlib.sha256((run40.D/k).read_bytes()).hexdigest(),info[v])
    def test_reject_incorrect_student(self):
        with patch.object(check.my_vit,'forward',return_value=torch.zeros(1,40,11)):
            with self.assertRaises(AssertionError):check.verify()
    def test_locked(self):
        with tempfile.TemporaryDirectory() as d:
            plan=dict(exercise=False,selection39='fixed',selection40='tail')
            run40.freeze(Path(d),plan)
            run40.freeze(Path(d),dict(plan,exercise='hash'))
            with self.assertRaises(c.Stop):run40.freeze(Path(d),dict(plan,selection40='other'))
    def test_39_mismatch(self):
        r=dict(pages=1,n=1,balance={},metrics=dict(cnn=dict(correct=1,wrong=0,hold=0,cer=0)))
        ref=dict(r,metrics=dict(tuned=dict(correct=0,wrong=1,hold=0,cer=1)))
        self.assertFalse(run40.match(r,ref))
        with self.assertRaises(c.Stop):run40.match(r,dict(ref,pages=2))
    def test_calibration_small(self):
        with patch.object(risk,'exact',return_value=pred('23')):
            rule=risk.build(None,[(None,'23')]*99,[(None,'23')]*99)
        self.assertEqual(rule['chosen'],'raw')
        self.assertFalse(rule['feasible'])
    def test_bad_candidate(self):
        self.assertEqual(risk.confidence({'chosen':'raw'},pred('')),-1.)
        self.assertEqual(risk.confidence({'chosen':'raw'},pred('8')),-1.)
        self.assertTrue(np.isfinite(risk.features(pred('00',1))).all())
    def test_gate(self):
        examples=[(pred('10',.3),'10' if i%3 else '11') for i in range(50)]
        gate=[(pred('10',.99),'10')]*150+[(pred('10',.1),'15')]*50
        with patch.object(risk,'exact',side_effect=lambda n,x,v:x):
            rule=risk.build(None,examples,gate)
        self.assertTrue(rule['feasible'])
        for key in ('brier','ece'):
            self.assertLessEqual(rule['gate'][rule['chosen']][key],rule['gate']['raw'][key])
    def test_unsafe(self):
        with patch.object(risk,'exact',return_value=pred('23')):
            rule=risk.build(None,[(None,'23')]*110,[(None,'24')]*110)
        self.assertFalse(rule['feasible'])
        self.assertIsNone(rule['cut'])
    def test_no_data(self):
        self.assertNotIn('metrics',score40.score({},None,[]))
    def test_scoring(self):
        src=[[(i,'00'),(i,'55')] for i in range(5)]
        nets=dict(cnn='00',vit='55',fp32='00',int8='')
        with patch.object(score40,'exact',side_effect=lambda net,x,early:pred(net)):
            r=score40.score(nets,dict(chosen='raw',cut=None),src)
        self.assertEqual(r['metrics']['vit']['changes'],{'correct_wrong':5,'wrong_correct':5})
        self.assertEqual(r['metrics']['int8']['hold'],10)
        self.assertEqual(r['metrics']['fp32']['changed_text'],0)
        self.assertEqual(r['confidence']['review']['strict']['hold'],10)
    def test_real_export(self):
        images=list(np.random.default_rng(40).random((5,32,160),dtype=np.float32))
        base=a.networks()['print']
        with tempfile.TemporaryDirectory() as d:
            fp,q,meta=eng.export(base.net,images,Path(d))
            self.assertGreater(meta['qdq'],0)
            self.assertEqual(meta['gru_int8_storage'],2)
            x=images[0][None,None]
            self.assertEqual(eng.Runner(q).forward(x).shape,(1,40,11))
            np.testing.assert_allclose(eng.Runner(fp).forward(x),eng.Runner(base.net).forward(x),atol=1e-4)
    def test_review_budget(self):
        rule=dict(chosen='raw',cut=None)
        report=risk.evaluate(rule,[pred('01')]*8,['correct']*6+['wrong']*2)
        self.assertEqual(report['review']['27.5pct']['hold'],2)
        self.assertIsNone(report['review']['strict']['risk'])
if __name__=='__main__':unittest.main()
