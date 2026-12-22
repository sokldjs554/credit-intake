"""Kit checks run in a separate process from PDF imports. No private models needed."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,unittest
import numpy as np
import run as job
from run import st
import prepare

class Checks(unittest.TestCase):
    def test_integrity(self):
        prepare.verify()
        self.assertEqual(job.base.reference(Path('.'))['fresh']['n'],1179)
    def test_digest_change(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            self.assertFalse(job.lock(p,'frozen',dict(n=1)))
            self.assertTrue(job.lock(p,'frozen',dict(n=1)))
            with self.assertRaises(job.c.Stop):job.lock(p,'frozen',dict(n=2))
    def test_zero_sample(self):
        stats=job.quality.audit()
        self.assertEqual(job.prev.tail({},None,[[]],stats),[])
        q,h=job.r.fresh_queue([],{},None,stats)
        self.assertFalse(any(q.values()))
        self.assertEqual(job.b.balance(0,Counter(),stats)['targets'],0)
        self.assertIsNone(st.interval([]))
    def test_no_overlap(self):
        from unittest.mock import patch
        prior=[('used',)]*job.r.FRESH
        with patch.object(job.r,'later',return_value=[('used',)]):
            with self.assertRaises(job.c.Stop):job.prev.tail({},None,[prior],{})
    def test_reasons(self):
        im=np.full((30,40),255,np.uint8)
        self.assertEqual(st.inspect(im)[0],'tiny')
        im[1:19,0:4]=0
        reason,flags,groups,_=st.inspect(im)
        self.assertEqual(reason,'tall')
        self.assertIn('left',flags)
        self.assertIn('edge',groups)
        im[1:19,0:4]=255
        im[5:15,8:12]=0
        self.assertEqual(st.inspect(im)[0],'eligible')
    def test_limit(self):
        rows=[(.9,True,True)]*99+[(.8,True,False)]
        self.assertEqual(st.lock_cut(rows),-1)
        self.assertEqual(st.lock_cut(rows[:-2]+rows[-1:]),.8)
        rows=[(.95,True,True)]*145+[(.1,True,False)]*55
        self.assertTrue(st.policy(rows,.1)['limits_met'])
        self.assertIsNone(st.lock_cut(rows+[(.1,True,False)]))
    def test_tie_and_empty(self):
        self.assertIsNone(st.lock_cut([(.9,True,True)]*90+[(.9,True,False)]*10))
        self.assertFalse(st.policy([],None)['limits_met'])
        self.assertIsNone(st.policy([(.1,True,True)],None)['risk'])
        x=st.policy([(1,False,False)]*6+[(.4,True,True)]*4,budget=True)
        self.assertEqual(x['hold'],6)
        self.assertFalse(x['limits_met'])
    def test_untrusted_digit(self):
        def p(s):return st.ocr.Prediction(s,.99,2,'',2,(s,s))
        self.assertEqual(st.choose([0]*21,[p(''),p('a1'),p('12')]),('',-1.))
        self.assertEqual(st.choose([0]*21,[p('01'),p('04'),p('99')])[0],'01')
    def test_fallback(self):
        im=np.full((20,35),225,np.uint8)
        class Reader:
            def __init__(self,vals):self.seq=iter(vals)
            def read(self,a):return next(self.seq),None,None,None
        for reads,y,third in [(('12','','12'),'12',0),(('12','23','23'),'23',1),
                              (('12','23','12','34'),'12',1)]:
            data=st.diagnose(Reader(reads),Reader(reads),[[(im,y)]])
            orig=data['by_model']['vit']['original']
            self.assertEqual((orig['correct'],orig['third']),(1,third))
    def test_new_model_digest(self):
        a=job.eng.StripViT()
        self.assertEqual(len(job.eng.digest(a)),64)

if __name__=='__main__':unittest.main()
