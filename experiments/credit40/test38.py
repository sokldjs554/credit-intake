import unittest,tempfile,json,hashlib,itertools
from pathlib import Path
from unittest.mock import patch
from collections import Counter
import numpy as np
import policy38 as a
import run38 as main
import eval38 as ev
import policy37 as p

def sample(*texts):
    return {k:p.Prediction(t,.7,2,'two',2,(t,t)) for k,t in zip(a.ORDER,texts)}

class Selector(unittest.TestCase):
    def setUp(self):
        self.m,self.meta=a.learn([[],[],[]])
    def test_candidate_only(self):
        for values in itertools.product(['','1','01','22','33','７８','123456789'],repeat=3):
            raw=sample(*values)
            for mode in ('pair','fusion'):
                avail=[v.text for v in a.pool(raw,mode).values() if p.valid(v.text)]
                value,conf,x=a.pick(self.m,raw,mode)
                self.assertIn(value,avail or [''])
                self.assertEqual(x is None,not avail)
    def test_no_old(self):
        raw=sample('01','01','23')
        self.assertNotIn('old',a.pool(raw,'fusion'))
        self.assertEqual(a.predict(self.m,raw)[0],'01')
    def test_pair_never_consults_hard(self):
        x=sample('','45','')
        self.assertEqual(a.pick(self.m,x,'pair'),('',0.,None))
    def test_fallback(self):
        self.assertEqual(a.predict(self.m,sample('','','07'))[0],'07')
    def test_missing(self):
        self.assertEqual(a.predict(self.m,sample('','0','x')),('',0.,-1.))
    def test_gate_edge(self):
        self.assertEqual(a.threshold([(.9,True)]*145+[(.1,False)]*55),.1)
        self.assertIsNone(a.threshold([(.9,True)]*144+[(.1,False)]*56))
        self.assertEqual(a.threshold([(.9,True)]*99+[(.9,False)]),0.)
        self.assertIsNone(a.threshold([(.9,True)]*98+[(.9,False)]))
    def test_tie(self):
        self.assertIsNone(a.threshold([(.5,False)]*5+[(.5,True)]*195))
    def test_missing_fit(self):
        self.assertIsNone(self.meta['threshold'])
        self.assertIsNone(a.threshold([]))
    def test_one_class(self):
        yes=[(sample('00','00','00'),'00')]*110
        m,meta=a.learn([yes,yes,yes])
        self.assertTrue(meta['feasible'])
        self.assertFalse(a.learn([yes,yes,yes[:99]])[1]['feasible'])
        self.assertFalse(a.learn([yes,yes,[(x,'01') for x,y in yes]])[1]['feasible'])
        self.assertTrue(np.isfinite(m['risk']).all())
    def test_calibration(self):
        c=a.calibration([1.,.5,-1.],['correct','wrong','hold'])
        self.assertAlmostEqual(c['brier'],.25/3)
        self.assertAlmostEqual(c['ece'],.5/3)
    def test_373(self):
        d=ev.Study(self.m,self.meta)
        x=np.ones((16,23),np.uint8)
        with patch.object(a,'read_all',return_value=(sample('123','12','12'),dict(old=1,print=2,hard=1))):
            for _ in range(373):d.add(x,'12',{},False)
        d.endpage(373)
        z=d.report()
        self.assertTrue(all(sum(g.values())==373 for g in z['print_errors'].values()))
        self.assertEqual(z['print_errors']['pattern'],{'longer':373})
        self.assertEqual(z['baseline_partition'],{'old_only':373})
        self.assertNotIn('123',z['print_errors']['pattern'])
        self.assertFalse(z['registration'])
    def test_empty(self):
        self.assertEqual(ev.Study(self.m,self.meta).report(),dict(n=0,pages=0,registration=False))
    def test_reference_changed(self):
        data=dict(n=4,pages=1,balance={},metrics={'vote':dict(correct=4,wrong=0,hold=0,cer=0.)})
        with self.assertRaises(main.c.Stop):main.verify_base(data,dict(data,metrics={'vote':dict(correct=3)}),{})
    def test_no_reuse(self):
        keys=sorted(map(str,range(1100)),key=lambda k:hashlib.sha256(main.s.SEED+k.encode()).digest())
        with patch.object(main.quality,'candidate',return_value=((1,1),[],1)):
            z=main.extra({k:k.encode() for k in keys},lambda x:x,[(k,) for k in keys[:512]],
                         [(k,) for k in keys[512:768]],main.quality.audit())
            self.assertEqual([v[0] for v in z],keys[768:1024])
    def test_short_tail(self):
        self.assertEqual(main.extra({},None,[],[('X',)],None),[])
    def test_lock(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)
            key={'selection37':'same','source38':'A'}
            main.locked(p,key)
            main.locked(p,key)
            with self.assertRaises(main.c.Stop):main.locked(p,dict(key,source38='B'))
    def test_fold(self):
        x=[hashlib.sha256(str(i).encode()).digest() for i in range(100)]
        self.assertEqual(set(map(main.fold,x)),{0,1,2})
        self.assertEqual(list(map(main.fold,x)),list(map(main.fold,x)))
    def test_counts(self):
        st=dict(selected={'numeric_cells':10},invalid_cells={'multi_frame':2})
        self.assertEqual(main.balance(7,Counter(duplicates=1),st)['targets'],10)
        with self.assertRaises(main.c.Stop):main.balance(10,Counter(),st)
    def test_sha(self):
        for n in ('37','38'):
            k='weights_sha' if n=='37' else 'sha'
            f=a.DIR/('print37.pt' if n=='37' else 'hard38.pt')
            self.assertEqual(main.sha(f),json.loads((a.DIR/('train'+n+'.json')).read_text())[k])
if __name__=='__main__':unittest.main()
