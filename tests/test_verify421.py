import json

import pytest

from tools.verify421 import WINDOWS, verify


def test_paired_windows_replay():
    assert verify(json.loads(WINDOWS.read_bytes())) == {
        'passed': 8, 'classified': 32, 'restored': 18,
        'transitions': {'0->1': 6, '0->3': 6, '2->4': 6}}


@pytest.mark.parametrize('case,key,value', [
    ('H07', 'ready_fields_match', False), ('H02', 'quarantined', False),
    ('H06', 'issues', []), ('N05', 'rows', 1)])
def test_success_flag_does_not_override_evidence(case, key, value):
    report = json.loads(WINDOWS.read_bytes())
    for r in report['rows']:
        if r['key'] == case:
            r[key] = value
    with pytest.raises(ValueError):
        verify(report)


def test_title_conflict_requires_valid_ocr():
    report = json.loads(WINDOWS.read_bytes())
    for row in report['rows']:
        if row['key'] == 'H07':
            row['trace'][1]['ocr']['2'] = 'other'
    with pytest.raises(ValueError, match='conflict evidence'):
        verify(report)
