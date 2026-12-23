import pytest
import json
from pathlib import Path
from audit62 import R, rows, process
from audit62b import R as second, spec, aggregate
from stage62.policy import evidence, decide
from stage62.refine import roles, refine
from stage62.review import pending
from stage62.infer import public_result
from check62 import check, check_second


def pair(first, second, split, reason="prior", level=4):
    pages = [first, second]
    f = evidence([(t, "") for t in pages], {})
    b = [dict(split=split, level=level, review=level >= 3, reason=reason)]
    r = dict(before=b, after=decide(b, f), features=f)
    return refine(r, roles(pages))[0]


@pytest.mark.parametrize(
    "title", ["보험금 청구서", "사고보험금청구서", "공제(보험)금청구서"]
)
def test_title_takes_precedence(title):
    x = pair(
        "보험금 청구서",
        title + "「보험금 청구를 위한 상세동의서」를 작성 후 함께 제출",
        0,
        "attached_claim_consent",
    )
    assert x["split"] and x["review"]


@pytest.mark.parametrize("glyph", ["\uf613", "\U000F0100", "\U001000ff"])
def test_private_glyph(glyph):
    x = pair(
        glyph.join("보험금청구서"),
        glyph.join("필수보험금청구를위한개인신용정보처리상세동의서"),
        1,
    )
    assert not x["split"] and x["review"]


def test_repeated_heading_not_new():
    x = pair(
        "대출거래약정서(가계) 은행용 약정조건에 동의합니다 서명",
        "대출거래약정서(가계) 은행용 약정조건에 동의합니다 제4조",
        0,
    )
    assert not x["split"]


def test_continuation():
    assert not pair("보험금 청구서", "보험금 청구서(2/2) 별첨 청구내용", 0)["split"]


def test_delayed_contract():
    x = pair(
        "기본약관",
        "은행은 본인에게 이 약정서상의 중요한 내용을 설명하고 사본을 교부하여야 합니다. 어음거래약정서 년 월 일",
        0,
    )
    assert x["split"] and x["review"]


@pytest.mark.parametrize(
    "text",
    [
        "이미 설정한 담보의 표시 년 월 일자 근저당권설정계약서",
        "간인 1. 은행여신거래기본약관과 이 계약서 사본을 수령하였습니까? 설명을 들었습니까?",
    ],
)
def test_reference_is_not_new(text):
    x = pair("담보 계약서", text, 1)
    assert not x["split"] and x["review"]


def test_safe_demotion():
    assert not pair(
        "보험금 청구서", "보험금 청구를 위한 상세동의서", 0, "attached_claim_consent"
    )["review"]
    assert pair(
        "보험금 청구서", "보험금 청구를 위한 상세동의서", 0, "attached_claim_consent", 5
    )["review"]


def test_attachments_not_assumed():
    assert pair("대출 약정서", "보험금 청구를 위한 상세동의서", 1)["split"]


def test_trace():
    r = rows(second / "predictions.jsonl")[0]
    data = public_result(r, {})
    assert not data["automatic_registration"]
    assert all(x["decision"] is None for x in data["review_queue"])
    assert len(data["pairs"]) == data["pages"] - 1
    assert "title" not in json.dumps(data)


def test_conflicts_top():
    q = pending(rows(second / "predictions.jsonl"), "original")
    assert len(q) == 25
    assert sum(x["conflict"] for x in q) == 6
    assert all(x["conflict"] for x in q[:6])
    assert all(x["decision"] is None for x in q)
    with pytest.raises(ValueError):
        pending([], "original")


@pytest.mark.parametrize(
    "case,packet,right,split", [("dev", 3, 11, 1), ("dev", 5, 2, 0), ("dev", 10, 5, 1)]
)
def test_real_failure(case, packet, right, split):
    r = next(
        r
        for r in rows(R / "predictions.jsonl")
        if r["variant"] == case and r["packet"] == packet
    )
    assert r["before"][right - 2]["split"] != split
    assert r["after"][right - 2]["split"] == split


def test_no_credit_for_flags():
    a = check()["groups"]
    b = check_second()["groups"]
    assert a["dev"]["after"]["exact_docs"] == 38
    assert b["original_bank"]["b"]["fp"] == 6
    assert b["original_bank"]["b"]["exact_docs"] == 10
    assert b["jpeg"]["b"]["silent"] == 2


def test_bad_record(tmp_path):
    for name in ["predictions", "timing", "regression"]:
        (tmp_path / (name + ".jsonl")).write_text("")
    for fn in (process, aggregate):
        with pytest.raises(ValueError):
            fn(tmp_path)
