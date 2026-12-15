import json, unittest
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from PIL import Image
from pypdf import PdfWriter
import numpy as np
from serving.split_pdf import review_ranges,split_pdf,render_pages
from serving.quantize_packet import PageCalibrationReader,elapsed_summary
from tools.demo_split import make_pdf

class TestInputs(unittest.TestCase):
    def test_calibration_restart(self):
        r=PageCalibrationReader(iter([{'x':1},{'x':2}]))
        self.assertEqual(r.get_next(),{'x':1})
        r.rewind()
        self.assertEqual([r.get_next() for _ in range(4)],[{'x':1},{'x':2},None,None])

    def test_nearest_rank(self):
        with self.assertRaises(ValueError):
            elapsed_summary([])
        x=list(range(30,0,-1))
        self.assertEqual(elapsed_summary(x),{'median_ms':15.5,'p95_ms':29})
        self.assertEqual(x[0],30)

    def test_invalid_counts_scores(self):
        for pages,z in [([],[]),(['1/1']*21,[1]*20),(['1/1'],[1]),(['1/2','2/2'],[np.nan])]:
            with self.assertRaises(ValueError):
                review_ranges(pages,z)

    def test_conflict_duplicate_and_single(self):
        self.assertEqual(review_ranges(['1/1'],[]),([(1,1)],[]))
        self.assertEqual(review_ranges(['1/2','2/2','1/1'],[-1,0]),([(1,2),(3,3)],[]))
        for hints,scores in [(['1/2','1/2'],[-1]),(['1/1','1/1'],[-1]),(['1/2','2/2'],[1]),(['2/2'],[])]:
            self.assertTrue(review_ranges(hints,scores)[1])

    def test_no_partial_output(self):
        data=make_pdf([Image.new('RGB',(336,470),'white')]*2)
        with patch('serving.split_pdf.ocr',side_effect=['1/1','']),patch('serving.split_pdf.ort_logits',return_value=np.array([1.])):
            row,files=split_pdf(data,None)
        self.assertEqual(files,[])
        self.assertEqual(row['reasons'],[(2,'unreadable')])

    def test_file_guards(self):
        w=PdfWriter()
        w.add_blank_page(width=336,height=470)
        w.encrypt('test')
        buf=BytesIO()
        w.write(buf)
        for data in [buf.getvalue(),b'',b'not a PDF',make_pdf([Image.new('RGB',(336,470),'white')]*21)]:
            with self.assertRaises(ValueError):
                render_pages(data)

    def test_all_saved_packet_decisions(self):
        root=Path(__file__).resolve().parents[1]
        v=json.loads((root/'records/11/split.json').read_text())
        for key,c in v['cases'].items():
            spans,flags=review_ranges(c['raw'],c['logits'])
            self.assertEqual(bool(flags),key=='hidden')
            if flags:
                self.assertEqual(c['files'],0)
            else:
                self.assertEqual([a for a,b in spans[1:]],c['expected_starts'])
