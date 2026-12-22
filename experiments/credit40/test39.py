import unittest,hashlib,itertools,tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
import run39 as run
import metrics39 as m
import policy37 as ocr
import policy38 as ranks
import policy39 as p
import train39 as t

def fixture(s):
    return ocr.Prediction(s,.7,2,'two',2,(s,s))
class Regression(unittest.TestCase):
    def test_confusion_all_short_strings(self):
        words=[''.join(z) for n in range(5) for z in itertools.product('01',repeat=n)]
        for y,b in itertools.product(words,repeat=2):
            pairs=list(m.align(y,b))
            self.assertEqual(sum(i!=j for i,j in pairs),run.c.edits(y,b))
            self.assertEqual(sum(i!=10 for i,j in pairs),len(y))
            self.assertEqual(sum(j!=10 for i,j in pairs),len(b))
    def test_trailing_missing(self):
        self.assertIn((9,10),list(m.align('129','12')))
        self.assertIn((10,9),list(m.align('12','129')))
    def test_direction(self):
        self.assertIn((4,7),list(m.align('041','071')))
    def test_route_boundary(self):
        self.assertFalse(p.route(p.Read('00',.9,4)))
        self.assertTrue(p.route(p.Read('00',.899,4)))
        self.assertTrue(p.route(p.Read('',1.,4)))
    def test_no_new_digits(self):
        for s,tuned in itertools.product(['','00','51','07','11'],['','0','49','１１','123456789']):
            b=p.Read(s,.5,4)
            r=p.combine(b,{'print':fixture(s),'old':fixture('11')},fixture(tuned),np.zeros(14))
            self.assertIn(r.text,('' ,s,tuned))
            self.assertTrue(not r.text or ocr.valid(r.text))
            self.assertEqual(r.calls,6)
    def test_keep(self):
        b=p.Read('02',.99,4)
        with patch.object(p,'base_read',return_value=(b,{})),patch.object(p.p,'exact') as fn:
            self.assertEqual(p.read('selective',{},None,{'pair':[]}),b)
            fn.assert_not_called()
    def test_recover(self):
        b=p.Read('',0.,4)
        with patch.object(p,'base_read',return_value=(b,{'print':fixture(''),'old':fixture('')})),patch.object(p.p,'exact',return_value=fixture('09')) as fn:
            self.assertEqual(p.read('selective',{'tuned':None},None,{'pair':[],'resolver':np.ones(14)}).text,'09')
            fn.assert_called_once()
    def test_untrained_fallback(self):
        b=p.Read('',0.,4)
        r=p.combine(b,{},fixture('91'),np.zeros(14))
        self.assertEqual((r.text,r.extra,r.calls),('',True,6))
    def test_empty_gate(self):
        self.assertFalse(p.calibrate([],[])['feasible'])
    def test_invalid_confidence(self):
        self.assertEqual(p.calibrated([0,1],p.Read('',.999,1)),-1.)
    def test_gate_isolated(self):
        rows=[(p.Read('01',.7,2),True)]*150+[(p.Read('02',.25,2),False)]*50
        r=p.calibrate(rows,rows)
        bad=p.calibrate(rows,[(p.Read('01',.9,2),False)]*200)
        self.assertEqual(r['scale'],bad['scale'])
        self.assertTrue(r['feasible'])
        self.assertFalse(bad['feasible'])
    def test_small_gate(self):
        rows=[(p.Read('01',.8,2),True)]*99
        self.assertIsNone(p.calibrate(rows,rows)['threshold'])
        self.assertIsNone(p.fit_scale(rows))
    def test_scale_monotone(self):
        a=[(p.Read('01',.8,2),True),(p.Read('02',.6,2),False)]*35
        w=p.fit_scale(a)
        self.assertIsNotNone(w)
        vals=[p.calibrated(w,p.Read('00',q,2)) for q in [0,.1,.49,.5,.9,1]]
        self.assertEqual(sorted(vals),vals)
    def test_tail_excludes_all_seen(self):
        keys=sorted(map(str,range(1060)),key=lambda v:hashlib.sha256(run.s.SEED+v.encode()).digest())
        grouped=[[(x,) for x in keys[a:b]] for a,b in [(0,512),(512,768),(768,1024)]]
        with patch.object(run.quality,'candidate',return_value=((1,1),[],1)):
            result=run.tail({k:k.encode() for k in keys},lambda x:x,grouped,run.quality.audit())
            self.assertEqual([v[0] for v in result],keys[1024:])
    def test_no_extra(self):
        self.assertEqual(run.tail({},None,[[('x',)]],{}),[])
        self.assertEqual(m.Study({}, {}, {}).report()['n'],0)
    def test_overlap(self):
        with patch.object(run.r,'later',return_value=[('a',)]):
            with self.assertRaises(run.c.Stop):run.tail({},None,[[('a',)],[('b',)]*256],{})
    def test_pinned(self):
        with tempfile.TemporaryDirectory() as d:
            v={'selection38':'x','source39':'y'}
            run.lock(Path(d),v)
            run.lock(Path(d),v)
            with self.assertRaises(run.c.Stop):run.lock(Path(d),dict(v,source39='z'))
    def test_reference(self):
        z={'balance':{},'pages':1,'n':1,'metrics':{'pair':dict(correct=1,wrong=0,hold=0,cer=0)}}
        run.verify(z,z)
        with self.assertRaises(run.c.Stop):run.verify(z,dict(z,pages=2))
        with self.assertRaises(run.c.Stop):run.verify(z,dict(z,metrics=dict(pair=dict(correct=0))))
    def test_ctc_target(self):
        rows=t.Digits([(np.zeros((32,160),np.float32),'00'),(np.ones((32,160),np.float32),'0109')])
        x,y,n=t.pack(list(rows))
        self.assertEqual(tuple(x.shape),(2,1,32,160))
        self.assertEqual(y.tolist(),[1,1,1,2,1,10])
        self.assertEqual(n.tolist(),[2,4])
    def test_training_min(self):
        with self.assertRaises(run.c.Stop):t.train(None,[])
    def test_training_mutation(self):
        from credit27.digits import AmountNet
        from types import SimpleNamespace
        t.torch.manual_seed(101)
        net=SimpleNamespace(net=AmountNet().eval(),read=lambda _:None)
        before=t.digest(net.net)
        rows=[(np.zeros((32,160),np.float32),'011')]*16
        tuned,h=t.train(net,rows)
        self.assertEqual(before,t.digest(net.net))
        self.assertNotEqual(before,t.digest(tuned.net))
        self.assertEqual(h['steps'],4)
        self.assertFalse(tuned.net.training)
if __name__=='__main__':unittest.main()
