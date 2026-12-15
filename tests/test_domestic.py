import pytest

from serving.domestic import classify, confirm, fuse, locate, number, spans
from tools.domestic_trial import development_examples, manifest, packet_score, score_cell


def test_label_not_a_list_or_body_reference():
    assert classify('□ 확인서 □ 증명서') is None
    assert classify('이 신청서의 내용을 읽어 주세요') is None
    assert classify('[필수] 기업 정보 수집·이용 동 의 서') == 'consent'
    assert classify('신용보증 변경 신청서') == 'application'
    assert classify('상환 위임장') == 'other'
    assert fuse('application', 'other') == (None, 'title_conflict')
    assert fuse(None, 'consent') == ('consent', 'ocr')


def test_boundary_and_joint_do_not_reward_missing_page():
    labels = ['consent', None, None, 'other']
    assert spans(labels) == [(1, 3, 'consent'), (4, 4, 'other')]
    result = packet_score(labels, [(1, 2, 'consent'), (3, 3, 'other'), (4, 4, 'other')])
    assert (result['tp'], result['fn'], result['joint'], result['held']) == (1, 1, 1, 1)
    assert packet_score([None], [(1, 1, 'consent')])['joint'] == 0


def test_period_and_label_alignment():
    def word(x, y, text):
        return (x-5, y-5, x+5, y+5, text)
    words = [word(150, 30, '2Q24'), word(210, 30, '2Q23'),
             word(20, 60, '영업수익'), word(210, 60, '7,000')]
    fields = ['영업수익']
    assert locate(words, fields, '2Q24')[fields[0]]['reason'] == 'missing_or_ambiguous_amount'
    words.append(word(150, 60, '0'))
    assert locate(words, fields, '2Q24')[fields[0]]['native'] == '0'
    assert locate(words, fields, '2Q23')[fields[0]]['reason'] == 'period_mismatch'
    words.append(word(20, 90, '영업수익'))
    assert locate(words, fields, '2Q24')[fields[0]]['reason'] == 'duplicate_label'
    assert locate([], fields, '2Q24')[fields[0]]['reason'] == 'missing_period'


@pytest.mark.parametrize('raw', ['-5', '(50)', '3,00', '1.3.4', '5%', '01', '2O1'])
def test_unsafe_numeric_format(raw):
    assert number(raw) is None
    assert confirm('5', raw) == (None, 'unreadable_ocr')


def test_agreement_and_location():
    assert confirm('0', '0.0')[0] == '0'
    assert confirm('1234', '1,234')[0] == '1234'
    assert confirm('200', '201') == (None, 'ocr_conflict')
    assert score_cell('5.0', [5, 5, 15, 15], '5', 14, 14) == 'correct'
    assert score_cell('5.0', [5, 5, 15, 15], '5', 14, 25) == 'wrong'
    assert score_cell(None, None, '5', 14, 25) == 'hold'


def test_frozen_sizes_and_isolation():
    forms = manifest('forms')
    docs = [d for g in forms for d in g['documents']]
    tables = manifest('statements') + list(development_examples())
    assert len({d['sha256'] for d in docs + tables}) == len(docs + tables)
    held = [d for g in forms if g['split'] == 'eval' for d in g['documents']]
    assert len(held) == 24 and sum(d['pages'] for d in held) == 54
    assert sum(d['split'] == 'eval' for d in tables) == 18
