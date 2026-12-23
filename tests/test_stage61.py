"""Mechanism, fail-closed and stored replay tests."""

import json
import pytest
from audit61 import spec, process, R, verify, rows, dev, measure
from check61 import check
from stage61.policy import observe, decide, needs_wide


def infer(texts, prior=0):
    f = observe(texts, {})
    n = len(texts) - 1
    b = dict(
        signals=[dict(back=False, sequence=False, terms=False)] * n,
        tags=["none"] * n,
        scores=[0.1] * n,
        expanded=[0.11] * n,
    )
    rec = dict(
        base=b,
        after=[dict(split=prior, review=False, reason="unchanged")] * n,
        obs=[
            dict(
                changed=False,
                labelled=False,
                citation=False,
                signed_before=False,
                new_title=False,
            )
        ]
        * n,
    )
    return decide(rec, f)


@pytest.mark.parametrize(
    "s",
    [
        "본인정보 제3자 제공요구서",
        "본인행정정보 제공요구서",
        "본인정보\x01제\x013자 제공요구서",
    ],
)
def test_requests(s):
    b = infer([("신청자 성명 서명", ""), (s, "")])[0]
    assert b["split"] == 1 and b["review"]


@pytest.mark.parametrize(
    "s",
    [
        "작성요령 본인정보 제3자 제공요구서",
        "구비서류목록 본인행정정보 제공요구서",
        "고객용 본인정보 제3자 제공요구서",
    ],
)
def test_references(s):
    assert not infer([("대출 계약서", ""), (s, "")])[0]["split"]


def test_boundary_override():
    pages = [
        ("보험금 청구서", ""),
        ("보험금 청구를 위한 필수 동의서", ""),
        ("보험금 청구를 위한 상세 동의서", ""),
        ("보험금 청구서 인적사항", ""),
    ]
    y = infer(pages, 1)
    assert [x["split"] for x in y] == [0, 0, 1]
    assert y[0]["review"] and y[1]["review"]
    assert infer(pages, 0)[-1]["reason"] == "next_claim"


def test_unrelated_consent():
    assert infer([("여신거래 약정서", ""), ("보험금 청구를 위한 상세동의서", "")], 1)[
        0
    ]["split"]


def test_table_no_header():
    y = infer([("제출인", ""), ("번호 제한사유 해당여부", "")])[0]
    assert not y["split"] and y["review"]


def test_opaque():
    assert infer([("", ""), ("", "")])[0]["review"]


@pytest.mark.parametrize(
    "n,s,want",
    [
        ("금융기관원본문서", "", False),
        ("", "", True),
        ("", "[별지 1] 정보제공", True),
        ("", "보험금청구를위한필수동의서", False),
    ],
)
def test_scheduler(n, s, want):
    assert needs_wide(n, s) == want


def test_all_boolean():
    o = observe([("원문비공개", ""), ("개인정보원문비공개", "")], {})
    for group in o.values():
        assert all(type(v) is bool for f in group for v in f.values())


def test_dropped_row(tmp_path):
    for x in ("predictions", "timing"):
        (tmp_path / (x + ".jsonl")).write_bytes(b"")
    with pytest.raises(ValueError):
        process(tmp_path)


def test_holdout():
    s = spec()
    assert len(s["docs"]) == 38
    assert sum(x["pages"] for x in s["docs"].values()) == 115
    assert (
        len({x["issuer"] for x in s["docs"].values() if x["track"] == "insurance"})
        == 15
    )


def test_replay():
    groups = check()["groups"]
    assert groups["dev"]["after"]["cut_consent"] == 0
    assert groups["dev"]["after"]["silent"] == 0
    assert groups["original_insurance"]["after"]["docs"] == 15
    assert groups["original_insurance"]["after"]["fn"] == 1
    assert groups["original_insurance"]["after"]["cut_consent"] == 1
    assert groups["original_insurance"]["after"]["silent"] == 0


def test_trace_corruption():
    r = rows(R / "predictions.jsonl")[0]
    r["after"][0]["split"] ^= 1
    with pytest.raises(ValueError):
        verify(r, dev(), dev()["packets"][0])


def test_dev_evidence():
    rs = rows(R / "predictions.jsonl")
    for packet, right, expected in [
        (2, 14, "request"),
        (3, 2, "attached_claim_consent"),
    ]:
        r = rs[packet - 1]
        b = r["after"][right - 2]
        assert b["reason"] == expected and b["review"]
        assert r["before"][right - 2]["split"] != b["split"]


@pytest.mark.parametrize("mode", ["selective", "full"])
def test_single_route(mode):
    from stage61.infer import route

    def fail(*a):
        raise AssertionError("unselected engine called")

    def read(*a):
        return {0: "임의의 제목"}

    rec = dict(after=[], obs=[], base=dict(signals=[], scores=[], tags=[], expanded=[]))
    result = route(
        b"",
        rec,
        [("", "")],
        mode,
        shortlist=read if mode == "selective" else fail,
        all_pages=read if mode == "full" else fail,
    )
    assert result["wide_pages"] == 1 and not result["automatic_registration"]
    assert "임의" not in str(result)
