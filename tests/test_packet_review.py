import json
from pathlib import Path
import tempfile
import unittest

from tools.recheck_packet_review import DIR, evaluate, replay
from tools.check_packet_review import make_documents
from tools.check_registration import LocalLedger, freeze
from serving.review_store import ReviewStore, RevisionConflict


class PacketTests(unittest.TestCase):
    def test_replay_submission(self):
        r = replay()
        self.assertEqual(r['tests'],44)
        self.assertEqual(len(r['rows']),14)
        self.assertEqual([x['issues'] for x in r['rows'][-3:]], [['duplicate:application'],['stale'],[]])

    def test_cross_product_and_reopen(self):
        r = evaluate()
        self.assertEqual(r,json.loads((DIR/'recheck.json').read_text()))
        self.assertEqual(r['extra']['exact'],72)
        self.assertEqual(r['extra']['false_pass'],0)
        self.assertEqual(r['extra']['false_hold'],0)
        self.assertEqual([i for i,x in enumerate(r['history']) if x['blocked']],[2,5,7])
        self.assertEqual(r['history'][-1]['issues'],['field:tax'])

    def test_edit_clears_checks_and_blocks_late_results(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/'sqlite.db'
            db, other = ReviewStore(file), ReviewStore(file)
            try:
                body = dict(pages=13,documents=make_documents())
                db.create('Q',body)
                ok = dict(packet_id='Q',revision=1,issues=[])
                other.complete(ok)
                self.assertEqual(db.snapshot('Q')['state'],'ready')
                with self.assertRaises(RevisionConflict):
                    db.complete(ok)
                db.replace('Q',1,body)
                for rev in [True, 2.0, 1, 3]:
                    with self.assertRaises(RevisionConflict):
                        other.complete(dict(ok,revision=rev))
                self.assertIsNone(db.snapshot('Q')['checked'])
                self.assertEqual(db.snapshot('Q')['issues'],['stale'])
                other.complete(dict(ok,revision=2,issues=['tax']))
                self.assertEqual(db.snapshot('Q')['issues'],['field:tax'])
            finally:
                db.close()
                other.close()

    def test_ledger_receiver(self):
        ledger = LocalLedger()
        self.addCleanup(ledger.conn.close)
        fields = dict(holder='가상',requested_krw='1',applied='2026-12-14',
                      closed='2025-12-31',expires='2026-12-15',end='2026-12-14')
        body = freeze('X',fields)
        status, receipt = ledger.put('token',body)
        self.assertEqual(status,'created')
        self.assertEqual(ledger.put('token',body),('reused',receipt))
        self.assertEqual(ledger.put('token',dict(body,requested_krw='3'))[0],'rejected')
        for token, new in [('token',freeze('X',dict(fields,requested_krw='3'))),
                           ('token',freeze('Y',fields)), ('other',body)]:
            self.assertEqual(ledger.put(token,new)[0],'conflict')
        self.assertEqual(ledger.lookup('sample-X'),receipt)
        self.assertIsNone(ledger.lookup('sample-Y'))
