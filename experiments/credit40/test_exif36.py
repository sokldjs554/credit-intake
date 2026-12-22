import unittest,io,copy,hashlib
from PIL import Image,ImageOps
import exif36 as m

def encoded(tag,fmt='PNG',multi=False,wh=(7,4)):
    im=Image.frombytes('L',wh,bytes(range(wh[0]*wh[1])))
    ex=Image.Exif()
    if tag:ex[274]=tag
    b=io.BytesIO()
    opts={'save_all':True,'append_images':[Image.new('L',wh,200)]} if multi else {}
    im.save(b,format=fmt,exif=ex,**opts)
    return b.getvalue()

class ExifTest(unittest.TestCase):
    def test_tags(self):
        for fmt in ('JPEG','PNG'):
            for t in range(5,9):
                with self.subTest(tag=t,fmt=fmt):
                    data=encoded(t,fmt)
                    self.assertEqual(m.classify(data,(4,7)),('exif',t,'swap_exif'))
                    with Image.open(io.BytesIO(data)) as im,m.orient(data,(4,7),t) as out:
                        self.assertEqual(out.tobytes(),ImageOps.exif_transpose(im).tobytes())
                        self.assertEqual(out.size,(4,7))
    def test_direct(self):
        for t in range(1,9):
            self.assertEqual(m.classify(encoded(t),(7,4))[0],'original')
    def test_square(self):
        self.assertEqual(m.classify(encoded(6,wh=(5,5)),(5,5))[0],'original')
    def test_no_rotation_inference(self):
        for t in [None,1,2,3,4,9]:
            self.assertEqual(m.classify(encoded(t),(4,7))[0],'dimension_mismatch')
    def test_multi(self):
        for wh in [(7,4),(4,7)]:
            self.assertEqual(m.classify(encoded(6,multi=True),wh)[0],'multi_frame')
    def test_wrong_direction(self):
        with self.assertRaises(m.c.Stop):m.orient(encoded(6),(4,7),8)
    def test_no_resize(self):
        self.assertEqual(m.classify(encoded(6),(5,7))[0],'dimension_mismatch')
    def test_original_duplicate_priority(self):
        # Both sources encode the same page. Only the original should be scored.
        data=encoded(6)
        with Image.open(io.BytesIO(data)) as raw:
            b=io.BytesIO()
            ImageOps.exif_transpose(raw).save(b,'PNG')
        orig=b.getvalue()
        def item(d,t):return (d,(4,7),[((0,0,4,7),'34')],t,hashlib.sha256(d).digest(),False)
        q=dict(original=[item(orig,None)],exif=[item(data,6)])
        def pred(x):return {k:('34',1.) for k in m.s.METHODS}
        ref=m.s.score([(Image.new('L',(4,7)),[((0,0,4,7),'34')])],pred,(set(),set()))
        stats=m.quality.audit()
        stats['selected'].update(pages=2,numeric_cells=2)
        r=m.evaluate(q,lambda x:x,(set(),set()),pred,stats,ref)
        self.assertEqual(r['balance'],dict(targets=2,scored=1,duplicates=1,unscorable=0))
        self.assertEqual(r['groups']['exif']['n'],0)
    def test_replay(self):
        d=dict(pages=1,n=1,metrics={'all/noise':dict(correct=1,cer=0.,p50_ms=7)},transitions={'correct_correct':1})
        e=copy.deepcopy(d)
        e['metrics']['all/noise']['p50_ms']=11
        self.assertTrue(m.replay_matches(d,e))
        e['metrics']['all/noise']['cer']=0.5
        self.assertFalse(m.replay_matches(d,e))
    def test_empty_hold(self):
        r=m.Summary()
        r.page([('12',{'noise':('',5),'pad':('13',4),'vote':('12',6)})])
        self.assertEqual(r.report()['transitions'],{'hold_correct':1})
        self.assertEqual(r.report()['metrics']['all/noise']['hold'],1)
if __name__=='__main__':unittest.main()
