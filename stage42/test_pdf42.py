import unittest
import pdf_job as pdf
class Titles(unittest.TestCase):
    prob=[.92,.08,0.,0.,0.]
    def test_unambiguous(self):
        out=pdf.resolve_title(self.prob,['기업 여신 신청서','기업여신신정서'],lambda:'기업여신신청서')
        self.assertEqual(out,(0,'confirmed',True))
    def test_disagree(self):
        out=pdf.resolve_title(self.prob,['기업 여신 신청서','기업여신신정서'],lambda:'재무제표')
        self.assertEqual(out[0],-1)
    def test_block(self):
        for p,r in [(self.prob,['기업여신신청서','재무제표']),([.89,.11,0.,0.,0.],['기업여신신청서','']),
                    (self.prob,['사업자등록증','?']),([],['기업여신신청서',''])]:
            self.assertEqual(pdf.resolve_title(p,r,lambda:self.fail('unsafe retry'))[0],-1)
    def test_guard(self):
        with self.assertRaises(ValueError):pdf.read_bytes('H07.pdf','x')
        with self.assertRaises(ValueError):pdf.digits41.cpu_model(pdf.ASSETS/'H07.pdf')
        with self.assertRaises(ValueError):pdf.server.register(dict(key='external',result={}))
if __name__=='__main__':unittest.main()
