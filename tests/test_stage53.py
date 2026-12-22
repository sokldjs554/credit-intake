import pytest
from stage53.context import predict


def run(*texts, p=0.8):
    n = len(texts)
    return predict(
        [(t, "") for t in texts],
        {"pair107": [p] * (n - 1), "pair143": [p] * (n - 1)},
        [[0] * n for _ in texts],
    )


def test_copy():
    t = "저축 계좌개설 신청서 " + ("설명 상세 기재사항 " * 20)
    assert not run(t + "은행보관용", t + "고객보관용")[0]["split"]
    assert run("예금신청서 은행용", "해외송금 신청서 고객용")[0]["split"]


def test_terms():
    assert run("예금신청서", "예금약관 [2025.1 개정, 2025.2 시행]")[0]["split"]
    assert not run("외환약정서", "제1조 적용범위 이 약정서는")[0]["split"]
    assert not run("기부신청서", "기부이용약관 제1조")[0]["split"]


def test_print():
    assert not run("신청서 2-254-2312", "상세 신청서 2-254-2312")[0]["split"]
    assert not run("보고서 (3-1)", "계약서 (3-2)")[0]["split"]


def test_missing():
    assert run("") == []
    with pytest.raises(ValueError):
        run("A", "B", p=float("nan"))
