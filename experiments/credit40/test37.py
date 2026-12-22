import itertools,unittest,hashlib
from unittest.mock import patch
from collections import Counter
import numpy as np
import metrics37 as m
import policy37 as p
import run37 as run

class Routing(unittest.TestCase):
    def test_all_vote_patterns(self):
        for seq in itertools.product(('','00','12','321','77'),repeat=3):
            views=[(t,.7) for t in seq]
            ref=run.s.old.select(views)[0]
            with patch.object(p,'one',side_effect=views) as r:
                early=p.exact(None,np.zeros((3,5),np.uint8),True)
                self.assertEqual(early.text,ref)
                self.assertEqual(early.calls,r.call_count)
    def test_border(self):
        g=np.arange(21,dtype=np.uint8).reshape(3,7)
        self.assertEqual([a.shape for a in p.padded(g)],[(5,9),(7,11)])
    def test_no_single_confidence_exit(self):
        img=np.full((20,50),250,np.uint8)
        img[2:17,6:39]=0
        with patch.object(p,'one',side_effect=[('12',.99),('22',.9),('22',.9)]):
            pred=p.adaptive(None,img)
            self.assertEqual((pred.text,pred.calls),('22',3))
    def test_flat(self):
        for v in [0,255]:
            self.assertIsNone(p.inspect_crop(np.full((15,32),v,np.uint8))[0])
    def test_rule(self):
        x=np.full((20,60),240,np.uint8)
        x[4:-4,3:12]=0
        x[0]=0
        copy=x.copy()
        info,kind=p.inspect_crop(x)
        self.assertEqual(kind,'ruling')
        self.assertLess(p.normalize(x,info).shape[1],60)
        np.testing.assert_array_equal(copy,x)
    def test_empty_forced_hold(self):
        self.assertTrue(m.decide_review([-1],0)[0])
        self.assertTrue(all(m.decide_review([.95,1],None)))
        self.assertTrue(m.decide_review([.3],.3)[0])
    def test_cap(self):
        self.assertTrue(m.passes(1,100,0,100))
        self.assertFalse(m.passes(1,99,0,99))
        self.assertFalse(m.passes(0,144,56,200))
        self.assertFalse(m.passes(0,0,200,200))
    def test_gate(self):
        rows=[dict(same=True,score=.8,exact=True)]*145+[dict(same=False,score=0,exact=False)]*55
        self.assertTrue(m.calibrate(rows)['feasible'])
        self.assertFalse(m.calibrate(rows[1:]+[rows[-1]])['feasible'])
    def test_triage(self):
        r=m.triage([1]*1443+[.1]*847,['correct']*1443+['wrong']*847,None)
        self.assertEqual(r['oracle_min_hold'],833)
        self.assertEqual(r['27.5pct']['hold'],629)
        self.assertFalse(r['27.5pct']['limits_met'])
        self.assertIsNone(r['strict']['risk'])
    def test_unconfirmed(self):
        img=np.full((20,50),250,np.uint8)
        img[7:12,5:35]=0
        with patch.object(p,'one',side_effect=[('11',.01),('11',.01),('12',.99),('33',.9)]):
            pred=p.adaptive(None,img)
            self.assertEqual((pred.text,pred.reason),('11','unconfirmed'))
    def test_recovered(self):
        img=np.full((20,50),250,np.uint8)
        img[7:12,5:35]=0
        with patch.object(p,'one',side_effect=[('11',.01),('11',.01),('12',.99),('12',.9)]):
            pred=p.adaptive(None,img)
            self.assertEqual((pred.text,pred.reason),('12','recovered'))
    def test_no_old_pages(self):
        keys=sorted(map(str,range(700)),key=lambda k:hashlib.sha256(run.s.SEED+k.encode()).digest())
        with patch.object(run.quality,'candidate',return_value=((1,1),[],1)):
            seq=run.later({k:k.encode() for k in keys},lambda x:x,[(keys[349],)],run.quality.audit())
            self.assertEqual([k[0] for k in seq],keys[350:606])
    def test_no_tail(self):
        self.assertEqual(run.later({'x':'x'},None,[('x',)],run.quality.audit()),[])
    def test_both_wrong(self):
        a=p.Prediction('09',.5,1,'raw',1,('09',))
        b=p.Prediction('09',.5,3,'three',3,('09',)*3)
        d=m.error(a,b,'098',np.full((4,9),240,np.uint8))
        self.assertEqual([d['pattern'],d['agreement'],d['distance']],['shorter','unanimous','one'])
    def test_ambiguous_gate(self):
        r=m.triage([-1.]*100,['wrong']*100,None)
        self.assertTrue(r['27.5pct']['over_budget'])
        self.assertFalse(r['27.5pct']['limits_met'])
    def test_invalid(self):
        self.assertTrue(p.valid('00'))
        for x in ('','1','1,000','abc','123456789','１２'):
            self.assertFalse(p.valid(x))
if __name__=='__main__':unittest.main()
