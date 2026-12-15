import json

from PIL import Image, ImageDraw
import pytest

from serving.application_cells import read_value, REGIONS
from serving.form_rotation import straighten
from tools.application_rehearsal import status
from tools.offline_cells import evaluate
from tools.registration_rehearsal import trial


def test_small_skew_and_blank():
    img = Image.new('L', (600, 840), 255)
    assert straighten(img)[1] == 0
    for y in (200, 250, 300, 350):
        ImageDraw.Draw(img).line((40, y, 560, y), fill=0, width=3)
    assert abs(straighten(img.rotate(-2.1, fillcolor=255))[1] - 2.1) <= .2
    assert straighten(img)[1] == 0


def test_negative_and_ambiguous_entries():
    assert read_value('12,345') == 12345
    for raw in ['0', '00', '-120', '1,00', '1O0', '1.2', '10 90', '']:
        assert read_value(raw) is None
    assert status(None, 120) == 'blank_filled'
    assert status(120, None) == 'missed'
    assert status(120, 121) == 'wrong'


def test_aggregate_has_no_labels_or_identifiers(tmp_path, monkeypatch):
    row = dict(id='A123456', annual_income=42315000, requested_krw=None, term_years=3)
    (tmp_path/'labels.json').write_text(json.dumps([row]))
    Image.new('L', (595, 842), 255).save(tmp_path/'A123456.png')
    answers = iter([42315000, 42315000, 500, 500, 3, 8])
    monkeypatch.setattr('serving.application_cells.recognize', lambda *args: next(answers))
    result = evaluate(tmp_path)
    assert not result['eligible_for_registration']
    assert result['counts']['annual_income']['correct'] == 1
    assert result['counts']['requested_krw']['blank_filled'] == 1
    assert result['counts']['term_years']['missed'] == 1
    assert 'A123456' not in str(result) and '42315000' not in str(result)


def test_duplicate_and_path_rejected(tmp_path, monkeypatch):
    row = dict.fromkeys(REGIONS)
    monkeypatch.setattr('serving.application_cells.recognize', lambda *args: None)
    for key in ('A000001', 'A000002'):
        Image.new('L', (595, 842), 255).save(tmp_path/(key+'.png'))
    for ids in (['../input'], ['A000001', 'A000002'], ['A000001', 'A000001']):
        (tmp_path/'labels.json').write_text(json.dumps([dict(row, id=k) for k in ids]))
        with pytest.raises(ValueError):
            evaluate(tmp_path)


def test_fresh_database_restart_and_collision():
    r = trial(4, 2)
    assert r['rows'] == r['verified_snapshots'] == r['distinct_receipts'] == 4
    assert r['stages']['modified_amount']['rows'] == 2
    assert r['stages']['duplicate_after_restart']['count'] == 8
