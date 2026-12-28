"""Layout integrity checks for the new synthetic forms and the actual OCR logs."""
from hashlib import sha256
import json

import pytest

from serving.print_zones import boxes
from tools.credit_forms import render, BS_CODES
from tools.refresh_print import OUT
from tools.intake_samples import TRAIN


@pytest.mark.parametrize('k', range(4))
def test_windows_and_labels(k):
    record = json.loads((OUT/'H02.json').read_text(encoding='utf-8'))
    for d in record['docs']:
        if d['adapted']['joint'] != k:
            continue
        for i,r in enumerate(d['rows']):
            lb, vb = boxes(k, i)
            assert (r['label_box'],r['value_box']) == (lb, vb)
            assert lb[2] < vb[0] and lb[1] == vb[1]
            assert r['label'].replace(' ','') == r['slot']
            if r['slot']=='기업번호':
                assert r['kor'].isdigit() and len(r['kor'])==6
    assert any(d['adapted']['joint']==k for d in record['docs'])


def test_distinct_pages_and_footer_hold():
    pages = list(render('normal', TRAIN[0]))
    assert len({sha256(im.tobytes()).digest() for im in pages}) == 13
    assert len({sha256(im.crop((0,0,1008,150)).tobytes()).digest()
                for im in [pages[i] for i in (0,3,4,8,9)]}) == 5
    hidden = list(render('hidden', TRAIN[0]))
    assert pages[5].tobytes() != hidden[5].tobytes()
    assert pages[5].crop((0,0,1008,1260)).tobytes() == hidden[5].crop((0,0,1008,1260)).tobytes()


def test_summary_matches_reports():
    record = json.loads((OUT/'H02.json').read_text(encoding='utf-8'))
    ledger = record['ledger']
    assert BS_CODES[6] == 228 and BS_CODES[15] == 383
    values = lambda n: [[c['value'] for c in r] for r in ledger[str(n)]['rows']]
    bs, pl, flow = map(values,(8,9,10))
    for period in (0,1):
        assert bs[6][period] == bs[15][period] == bs[11][period]+bs[14][period]
        assert bs[1][period] == flow[-1][period]
        assert pl[-1][period] == flow[1][period]
    assert bs[13][1] + pl[-1][0] == bs[13][0]
    assert record['docs'][3]['rows'][2]['value'].replace(' ','') == f"{pl[0][0]//1000}백만원"
