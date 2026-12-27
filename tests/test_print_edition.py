"""Display regressions for the synthetic print edition. No new generalization claims."""
import json
from hashlib import sha256

import pytest

from tools.refresh_print import cases, OUT, KEYS
from webapp import server


def load(stem):
    return json.loads((OUT / f'{stem}.json').read_text(encoding='utf-8'))


def test_distinct_inputs_and_unchanged_baseline():
    index = load('index')
    assert set(index) == set(KEYS) == set(server.NAMES)
    training = load('training')
    assert len(set(training['training_pdfs'])) == 6
    assert training['initial_sha256'] == sha256((server.REC/'heads.json').read_bytes()).hexdigest()
    assert set(training['training_pdfs']).isdisjoint(v['sha256'] for v in index.values())
    assert load('heads')['baseline'] == json.loads((server.REC/'heads.json').read_text())['adapted']


@pytest.mark.parametrize('spec', list(cases()), ids=lambda s:s['key'])
def test_records_match_new_packet(spec):
    key = spec['key']
    result = load(key)
    row = load('index')[key]
    assert row['sha256'] == result['sha256'] != spec['sha256']
    assert len(result['split']['raw']) == row['pages'] == spec['spans'][-1][-1]
    assert row['issues'] == result['adapted']['issues']
    assert result['http']['action'] == row['action']
    assert row['action'] == ('registered' if key in ('H07', 'N01') else 'blocked')
    if key == 'H06':
        assert result['docs'] == [] and row['issues'] == ['footer']
        return
    assert result['split']['spans'] == spec['spans']
    assert [d['adapted']['joint'] for d in result['docs']] == spec['types'] == row['new_head']
    assert [d['baseline']['joint'] for d in result['docs']] == row['old_head']
    for d in result['docs']:
        for field in d['rows']:
            assert field['page'] == d['range']['first']
            assert field['label'].replace(' ', '') == field['slot']


def test_evidence_and_holds():
    def numbers(k):
        return [(r['page'], r['kor'], r['value']) for d in load(k)['docs']
                for r in d['rows'] if r['slot'] == '기업번호']
    assert numbers('H07') == [(n, '331207', '831207') for n in (1,4,5,10)]
    assert numbers('N05')[1] == (4, '720303', '')
    assert load('N08')['adapted']['issues'] == ['field:sales']
    assert load('H03')['adapted']['issues'] == ['field:tax']
    assert load('H02')['adapted']['issues'] == ['duplicate:application']


def test_reject_reuse_of_old_or_wrong_pdf(monkeypatch):
    monkeypatch.setattr(server, 'print_edition', lambda: True)
    with pytest.raises(ValueError, match='different PDF'):
        server.example('H07', b'not the new packet')
