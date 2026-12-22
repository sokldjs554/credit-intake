import pytest
from stage52.continuity import describe, segment


def run(*titles, p=0.96):
    return [r["split"] for r in segment([describe(t, "") for t in titles], [p] * (len(titles) - 1))]


def test_bundle():
    assert run(
        "은행용 지급보증거래 신청서",
        "[은행용] 지급보증거래 이용약관",
        "고객용 지급보증거래 신청서",
        "[고객용] 지급보증거래 이용약관",
        "외환 신청서",
    ) == [0, 0, 0, 1]


def test_copies():
    assert run(
        "카드재발급신청서(당사용)", "카드재발급신청서(고객교부용)", "해지신청서(고객용)"
    ) == [0, 1]
    assert run("자동차신청서", "자동차신청서", p=0.03) == [1]
    assert run("당사용 대출신청서", "고객용 대출신청서", "당사용 대출신청서") == [0, 1]
    assert run("당사용 대출신청서", "해지신청서", "고객용 대출신청서") == [1, 1]


def test_terms():
    assert run("환전신청서", "환전이용약관", "국외송금약관", "제3조 환급") == [0, 1, 0]
    assert run("환전신청서", "기기임대약관") == [1]
    assert run("추가약정서", "추가약정서", p=0.01) == [1]
    assert not describe("대출약정서 본인은 고객교부용을 수령합니다", "").copy


def test_series():
    assert run("청구신청서. 1/4", "청구신청서 2/4", "별도 내용", "기재란", "계약신청서 1/2") == [
        0,
        0,
        0,
        1,
    ]
    assert run("계약신청서 #XYZ-132", "유의사항 #XYZ-132", "동의서 #XYZ-133", p=0.02) == [0, 1]


def test_ocr():
    assert run("", "", p=0.17) == [0]
    assert describe("", "고객용 대출 신청서").copy
    assert not describe("신청서\n" + "가" * 55 + "고객용", "").copy


@pytest.mark.parametrize("scores", [[], [0.1, 0.3], [float("nan")], [-0.1], [1.1]])
def test_bad(scores):
    with pytest.raises(ValueError):
        segment([describe("", "")] * 2, scores)
