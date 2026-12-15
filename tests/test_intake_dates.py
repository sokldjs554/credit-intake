"""Regression checks for submitted rules and the separate synthetic calendar comparison."""
import json
import unittest
from datetime import datetime, timezone, timedelta
from rules import intake_dates
from tools.recheck_dates import DIR, evaluate, replay


class IntakeDateTests(unittest.TestCase):
    def test_replay_submitted_scenarios(self):
        r = replay()
        self.assertEqual(r['tests'], 35)
        self.assertEqual(len(r['rows']), 11)
        self.assertEqual([i for i,x in enumerate(r['rows'],1) if not x['issues']], [1,11])
        self.assertEqual(r['rows'][9]['issues'], ['request','tax'])
        self.assertEqual(r['rows'][10]['sales'], 0)

    def test_boundary_study(self):
        result = evaluate()
        self.assertEqual(result, json.loads((DIR/'recheck.json').read_text()))
        self.assertEqual((result['groups'],result['variants'],result['wrong_dates']), (32,96,0))
        self.assertEqual(result['utc'], dict(false_pass=4,false_hold=20,exact=72))
        self.assertEqual(result['seoul'], dict(false_pass=0,false_hold=0,exact=96))

    def test_one_microsecond_rollover(self):
        midnight = datetime(2027,12,31,15, tzinfo=timezone.utc)
        fields = dict.fromkeys(['applied','closed','issued','expires','start','end'], '2027.12.31')
        self.assertEqual(intake_dates.date_issues(fields,midnight-timedelta(microseconds=1)), [])
        self.assertEqual(intake_dates.date_issues(fields,midnight), ['tax'])
        self.assertEqual(intake_dates.date_issues(fields,midnight.replace(tzinfo=None)), ['received_at'])

    def test_century_and_malformed_inputs(self):
        self.assertEqual(intake_dates.parse_day('2000.02.29').isoformat(), '2000-02-29')
        for value in ['2100-02-29','0000-01-01','2000.02-29','2026-W01-1','2026-01-01Z', True]:
            self.assertIsNone(intake_dates.parse_day(value))
