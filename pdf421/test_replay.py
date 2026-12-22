"""Run from extracted credit42 with pdf421 on the import path."""
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
import paired as p
import replay

class Replay(unittest.TestCase):
    def test_identity(self):
        self.assertTrue(replay.checked(Path.cwd()))
        with TemporaryDirectory() as path:
            root=Path(path)
            (root/'SHA256SUMS').write_bytes(b'')
            self.assertFalse(replay.checked(root))
    def test_different_kernel_predictions(self):
        for key in (1,3,4):
            probs=[0.0]*5
            probs[key]=1.
            with patch.object(p,'recognize',return_value=p.title_review.TITLES[key]):
                trace=p.inspect_title(Image.new("L",(336,470)),[1.,0.,0.,0.,0.],probs,1,1)['trace']
            self.assertEqual(trace['old'],-1)
            self.assertEqual(trace['old_reason'],'disagree')
            self.assertEqual(trace['reference'],key)
            self.assertEqual(trace['chosen'],key)
    def test_recover_two_consistent(self):
        p0=[.95,0.,.05,0.,0.]
        self.assertEqual(p.decide(p0,['?',''],lambda scale:'기업여신신청서')[:2],(0,'extra_scales'))
    def test_extra_conflict(self):
        z=p.decide([.95,0.,.05,0.,0.],['?',''],lambda scale:'재무제표' if scale==1 else '기업여신신청서')
        self.assertEqual(z[0],-1)
    def test_never_override(self):
        for probs,txt in [([1.,0.,0.,0.,0.],['기업여신신청서','재무제표']),
                          ([1.,0.,0.,0.,0.],['재무제표','재무제표']),([],['','']),
                          ([.7,0.,.3,0.,0.],['?',''])]:
            self.assertEqual(p.decide(probs,txt,lambda _:self.fail('retry'))[0],-1)
    def test_no_valid(self):
        self.assertEqual(p.decide([1.,0.,0.,0.,0.],['?',''],lambda _:'')[0],-1)
    def test_only_one(self):
        self.assertEqual(p.decide([1.,0.,0.,0.,0.],['?','기업여신신청서'],lambda _:'')[0],-1)
    def test_model_not_swappable(self):
        with self.assertRaises(ValueError):
            p.digits41.cpu_model(Path('pdf42/H07.pdf'))
    def test_split_disagreement(self):
        import numpy as np
        class Fake:
            def run(self,names,tensors):
                return np.zeros(12),np.zeros((13,512))
        data=(p.ASSETS/'H07.pdf').read_bytes()
        with patch.object(p,'review_ranges',side_effect=[([(1,13)],[]), ([(1,12),(13,13)],[])]),patch.object(p,'recognize',return_value=''):
            r=p.analyze(data,[(Fake(),'out')]*2,None,None)
        self.assertEqual(r['adapted']['issues'],['split_conflict'])
        self.assertEqual(r['docs'],[])
        with self.assertRaises(ValueError):
            p.server.register({'key':'H07','result':r})

if __name__=='__main__':unittest.main()
