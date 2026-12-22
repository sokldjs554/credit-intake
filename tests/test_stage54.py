import pytest
from stage54.evidence import refine, signals


def pair(x, y, cut=False, reason="visual107"):
    return refine([(x, ""), (y, "")], [dict(split=int(cut), reason=reason, review=False)])[0]


def test_fresh_start():
    a = pair("이전 상품 작성예시", "고용내용확인서\n [1/2] 관리번호 R-A")
    assert a["split"] == 1 and a["review"] and "override" in a["flags"]
    assert not pair("이전 상품 작성예시", "고용내용확인서 2026/01/02")["split"]


def test_footer_overrides_title():
    foot = "\n본 안내문의 회사 로고 및 상표는 권리자에게 귀속됩니다. 04/2024      "
    a = pair("신청서" + foot + "1", "별도 서비스 신청서" + foot + "2", True, "distinct_title")
    assert a["split"] == 0 and a["review"]
    assert pair("신청서" + foot + "1", "별도 서비스 신청서" + foot + "1", True, "distinct_title")[
        "split"
    ]


def test_running_law():
    assert not pair("신용 거래 약관 제1조", "신용 거래 약관 제7조", True, "terms_restart")["split"]
    assert pair("신용 거래 약관 제2조", "신용 거래 약관 제1조", True, "terms_restart")["split"]


def test_copies():
    assert not pair("자금이체 신청서 은행용", "자금이체 신청서 고객보관용", True)["split"]
    assert pair("자금이체 신청서 은행용", "할부금융 신청서 고객보관용", True)["split"]
    assert not pair("계좌거래신청서", "보험계약확인서 [1/2]", False, "client_counterpart")["split"]


def test_missing_and_scan():
    assert pair("", "")["review"]
    assert signals("", "신탁거래 신규 신청서", "[2/3]").counter == (2, 3)
    with pytest.raises(ValueError):
        refine([], [])
    with pytest.raises(ValueError):
        refine([("a", "")], [{}])
