"""Kit-level tests. From the original replay directory: python /path/to/local41/test_recovery.py."""
import tempfile, unittest, json
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import check as app


class Recovery(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.ref = app.reference(self.root)

    def test_no_previous_results_folder_required(self):
        self.assertFalse(list(self.root.iterdir()))
        self.assertEqual(self.ref['fresh']['n'], 1179)
        self.assertTrue(0 < self.ref['rule']['cut'] < 1)
        self.assertEqual([x['balance']['scored'] for x in app.expected(self.ref)],
                         [2290,1164,1216,1120,1179])

    def test_pinned_copy_with_changed_name(self):
        template = app.BASE/'evidence/user-windows'/('comparison-40-'+app.IDENT+'.json')
        copy = self.root/'comparison-40 (2).json'
        copy.write_bytes(template.read_bytes())
        with patch.object(Path,'glob',return_value=iter([copy])):
            self.assertEqual(app.reference(self.root),self.ref)

    def test_corruption_blocked(self):
        copy = self.root/'comparison-40.json'
        copy.write_text('{}')
        with patch.object(Path,'glob',side_effect=lambda *args: iter([copy])):
            with self.assertRaises(app.c.Stop):
                app.reference(self.root)

    def test_missing_all_three(self):
        self.assertEqual(app.locate(self.root,self.ref),{})

    def test_renamed_moved_and_tampered_models(self):
        folder=self.root/'private-40-relocated'
        folder.mkdir()
        for i,(k,filename) in enumerate(app.FILES.items()):
            blob=b'a'*(10+i)
            (folder/('copy '+filename)).write_bytes(blob)
            self.ref['setup']['files'][k]=dict(bytes=len(blob),sha256=sha256(blob).hexdigest())
        self.assertEqual(set(app.locate(self.root,self.ref)),set(app.FILES))
        (folder/'copy vit.pt').write_bytes(b'b'*11)
        self.assertEqual(set(app.locate(folder,self.ref)),{'cnn','fp32'})

    def test_sources_and_label_order(self):
        groups=[[(str(i),bytes([i]))] for i in range(5)]
        hashes=['hash'+str(i) for i in range(5)]
        p=self.ref['plan']
        q=p['previous']
        a=q['previous']
        a['prior_hashes']=[sha256(b'').hexdigest()]*2
        for i,part in enumerate([a,a,a,q,p]):
            part['source'+str(36+i)]=hashes[i]
            part['selection'+str(36+i)]=app.r.signature(groups[i])
        seen=(set(),set())
        app.check_identity(self.ref,seen,groups,hashes)
        for i in range(5):
            bad=hashes.copy()
            bad[i]='bad'
            with self.assertRaises(app.c.Stop):
                app.check_identity(self.ref,seen,groups,bad)
        with self.assertRaises(app.c.Stop):
            app.check_identity(self.ref,seen,groups[::-1],hashes)
        with self.assertRaises(app.c.Stop):
            app.check_identity(self.ref,({b'x'},set()),groups,hashes)

    def test_aggregate_and_decoder(self):
        import numpy as np
        import digits41
        weight=app.BASE/'print37.pt'
        net=app.load_model(app.AmountNet,weight,app.sha(weight))
        with np.load(app.HERE/'fixture.npz') as f:
            rows=list(zip(f['gray'],f['old'],strict=True))
        out=app.parity(net,net,self.ref['rule'],rows)
        self.assertEqual(out['text_changes'],0)
        self.assertEqual(app.demo(net.forward),{'agree':4})


if __name__=='__main__':
    app.eng.torch.set_num_threads(1)
    unittest.main()
