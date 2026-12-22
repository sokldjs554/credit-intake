"""Standalone recovery controls. Only generated fixtures and old kit assets are used."""
import sys, unittest, json, shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from copy import deepcopy

kit=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(kit/'stage42'))
import inputs as d
import recovery43 as rec
from practice.my_vit import step
from margins import fixtures

class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d.check_code()
        rec.torch.set_num_threads(1)
        d.job.cv2.setNumThreads(1)
        temp=TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        home=Path(temp.name)
        cls.ref=d.base.reference(home)
        cls.raw=[(v['normal'],y) for _,y,v in fixtures()]
        cls.first=[cls.raw[:32]]
        rows=[(d.eng.transform(a,'original'),y) for a,y in cls.first[0]]
        cls.original=home/'original'
        model=d.base.load_model(d.base.AmountNet,d.base.BASE/'print37.pt',
              cls.ref['plan']['previous']['previous']['models']['print'])
        try:
            rec.torch.set_flush_denormal(True)
            _,cls.ref['setup']=d.eng.prepare(model,rows,cls.original,step=step)
        finally:
            rec.torch.set_flush_denormal(False)
        cls.rule=dict(selection=d.SPLIT42,networks=['a','b'])
        cls.sha=d.job.stable_digest(cls.rule)

    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.private=self.root/'private-40-test'
        self.private.mkdir()
        self.policy=self.root/'policy-42-v1.json'

    def plan(self):
        return rec.plan(self.root,self.ref,self.root,self.sha,d.SPLIT42)

    def copy(self,key,name=None):
        file=d.base.FILES[key]
        dest=self.private/(name or file)
        shutil.copyfile(self.original/file,dest)
        return dest

    def test_full_recovery(self):
        a,b,fp,info=rec.load_models(self.ref,self.plan(),self.root,self.first)
        self.assertEqual(info['restored'],['cnn','vit','fp32'])
        self.assertEqual(d.eng.digest(a.net),self.ref['setup']['train']['trained'])
        self.assertEqual(d.eng.digest(b.net),self.ref['setup']['vit']['trained'])
        self.assertEqual(fp.read(self.raw[0][0])[0],a.read(self.raw[0][0])[0])
        self.assertEqual(set(self.plan()[0]),set(d.base.FILES))

    def test_policy_rebuilt_from_recovered_models(self):
        # Match a new training run to the saved teacher path, including the ranker.
        nets=d.job.start_models({k:self.original/v for k,v in d.base.FILES.items()},self.ref)
        train=(self.raw[32:232]*12)[:2380]
        score=[[(a,y if i%2 else '0'+y) for i,(a,y) in enumerate(self.raw[232:248])]]
        cal=[self.raw[248:264]]
        students,_=d.st.train_pair(*nets[:2],train)
        old=[nets[2],*students]
        weights=d.st.fit_ranker(old,score)
        cut=d.st.lock_cut(d.st.get_queue(old,weights,cal))
        target=dict(selection=d.SPLIT42,networks=[d.eng.digest(m.net) for m in students],
                    weights=weights,cut=cut)
        with patch.object(d,'POLICY42',d.job.stable_digest(target)):
            cnn,_,report=d.restore(self.ref,self.plan(),self.root,
                       [self.first,[train[:1164]],[train[1164:]],score,cal,None,None])
        self.assertEqual(d.eng.digest(cnn.net),target['networks'][0])
        self.assertTrue(report['policy_rebuilt'] and report['matched_42'])
        self.assertFalse(self.policy.exists())

    def test_partial_changed_file_and_renamed_vit(self):
        self.policy.write_text(json.dumps(self.rule))
        self.copy('vit','copy (1).pt')
        file=self.copy('cnn')
        damaged=b'x'+file.read_bytes()[1:]
        file.write_bytes(damaged)
        req=self.plan()
        self.assertEqual(req[1],dict(cnn='mismatch',vit='matched',fp32='missing'))
        with patch.object(rec,'export_fp32',side_effect=AssertionError):
            *_,fp,report=rec.load_models(self.ref,req,self.root,self.first)
        self.assertEqual(file.read_bytes(),damaged)
        self.assertEqual(report['restored'],['cnn'])
        self.assertIsNone(fp)

    def test_policy_avoids_fp32_without_reads_from_training(self):
        self.policy.write_text(json.dumps(self.rule))
        for k in ['cnn','vit']:self.copy(k)
        with patch.object(rec,'rebuild',side_effect=AssertionError):
            *_,fp,info=rec.load_models(self.ref,self.plan(),self.root,None)
        self.assertIsNone(fp)
        self.assertFalse(info['restored'])

    def test_missing_vit_only(self):
        self.copy('cnn')
        self.copy('fp32')
        *_,report=rec.load_models(self.ref,self.plan(),self.root,self.first)
        self.assertEqual(report['restored'],['vit'])

    def test_corrupt_policy_requires_exact_fp32(self):
        self.policy.write_bytes(b'bad')
        self.copy('cnn')
        self.copy('vit')
        self.assertIsNone(self.plan()[2])
        *_,info=rec.load_models(self.ref,self.plan(),self.root,self.first)
        self.assertEqual(info['restored'],['fp32'])
        self.assertEqual(self.policy.read_bytes(),b'bad')

    def test_changed_policy_rejected(self):
        self.policy.write_text(json.dumps(dict(self.rule,networks=[])))
        self.assertIsNone(self.plan()[2])

    def test_wrong_retraining_digest_stops(self):
        bad=deepcopy(self.ref)
        bad['setup']['train']['trained']='-'
        with self.assertRaises(d.c.Stop):
            rec.load_models(bad,self.plan(),self.root,self.first)
        self.assertFalse(list(self.root.rglob('ocr.pt')))

    def test_changed_fp32_stops_before_load(self):
        for k in d.base.FILES:self.copy(k)
        request=self.plan()
        request[0]['fp32'].write_bytes(b'bad')
        with patch.object(d.eng,'session',side_effect=AssertionError), self.assertRaises(d.c.Stop):
            rec.load_models(self.ref,request,self.root,None)

    def test_truncated_and_outside_scope(self):
        self.copy('vit').write_bytes(b'x')
        other=self.root/'private-43-old'
        other.mkdir()
        shutil.copyfile(self.original/'vit.pt',other/'vit.pt')
        self.assertEqual(self.plan()[1]['vit'],'mismatch')
        self.assertFalse(self.plan()[0])

if __name__=='__main__':unittest.main()
