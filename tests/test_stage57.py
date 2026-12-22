import pytest
import json
from audit57 import R, spec, rows, compare, check_row
from stage57.policy import attachment, decide


def one(old, score, reason="fusion", **kwargs):
    evidence = dict(text=True, notice=False, appendix=False, consent=False)
    evidence.update(kwargs)
    return decide(
        [dict(split=old, review=bool(old), reason=reason)], [score], [evidence]
    )[0]


def test_notice_requires_matching_heading():
    h = "전자금융서비스이용약관"
    assert attachment([h + "개정안", "구조문", h + "제1조"]) == [False, True]
    assert not attachment([h + "공시사항", "자동이체이용약관제1조"])[0]
    assert not attachment([h + "공시사항", "저축신청서", h + "제1조"])[-1]
    assert not attachment([h + "공시사항"] + ["표"] * 6 + [h + "제1조"])[-1]
    assert not attachment([h + "제1조", h + "제1조"])[0]


@pytest.mark.parametrize("old,q", [(1, 0.01), (0, 0.99)])
def test_missing_text_returns_original(old, q):
    assert one(old, q, text=False, notice=True)["split"] == old


def test_notice_and_prior_protection():
    assert one(1, 0.99, notice=True)["split"] == 0
    assert one(1, 0.01, consent=True)["split"] == 1
    assert one(1, 0.99, appendix=True)["split"] == 0
    assert one(0, 0.99, reason="protected")["split"] == 0


def test_changes_always_reviewed():
    for v in [one(1, 0), one(0, 1), one(1, 0.9, notice=True)]:
        assert v["review"] and "change" in v["flags"]
    assert one(0, 0.5)["split"] == 1


@pytest.mark.parametrize("q", [-1, 2, float("nan"), float("inf")])
def test_bad_scores(q):
    with pytest.raises(ValueError):
        one(0, q)


def test_bad_metadata():
    with pytest.raises(ValueError):
        one(1, 0.5, text="false")
    with pytest.raises(ValueError):
        decide([], [], [{}])


def test_manifest():
    d = spec()
    docs = list(d["docs"].values())
    assert len({r["sha256"] for r in docs}) == 22
    assert sum(r["pages"] for r in docs) == 99
    assert max(r["max_prior"] for r in docs) < 0.94
    assert sum(len(r["terms"]) for r in docs) == 3
    assert sum(len(d["packets"][i - 1]) for i in d["unseen_packets"]) == 11


def test_tamper_detection():
    r = rows(R / "dev.jsonl")[0]
    check_row(r)
    r["after"][0]["split"] ^= 1
    with pytest.raises(ValueError):
        check_row(r)


def test_layout_no_filename_or_metadata():
    import fitz
    import numpy as np
    from PIL import Image
    from stage57.layout import pages, pair

    im = Image.new("L", (128, 176), 255)
    with fitz.open() as f:
        f.new_page().insert_text((10, 20), "Title 1")
        a = pages(f.tobytes(), [im])[0]
        f.set_metadata({"title": "some other title"})
        b = pages(f.tobytes(), [im])[0]
        assert np.array_equal(pair(a, a), pair(a, b))
        assert len(pair(a, b)) == 125


def test_no_review_lost_on_development():
    for r in rows(R / "dev.jsonl"):
        assert all(
            not a["review"] or b["review"]
            for a, b in zip(r["before"], r["after"], strict=True)
        )


def test_shared_start_clock():
    from audit57 import durations

    for label in ["extra_ms", "total_ms"]:
        assert durations({"prior_ms": 100, label: 110}) == (100, 10, 110)
    with pytest.raises(ValueError):
        durations(dict(prior_ms=20, extra_ms=4, total_ms=24))


def test_counterexample_requires_review():
    # A standalone copy with the same title after a notice can still be merged.
    topic = "신규전자서비스이용약관"
    flag = attachment([topic + "개정안", topic + "제1조"])[0]
    record = one(1, 1, notice=flag)
    assert record["split"] == 0 and record["review"]


def test_same_title_standalone():
    from stage57.veto import relation

    x = "전자금융거래기본약관"
    assert relation([x + "개정대비표", x + "제1조"]) == ["ambiguous"]
    assert relation([x + "공시사항", x + "제1조"]) == ["notice"]
    assert relation(["다른내용공시사항", x + "제1조"]) == ["none"]


@pytest.mark.parametrize("base", [0, 1])
@pytest.mark.parametrize("p", [0, 0.1999, 0.2, 0.5, 1])
def test_never_create_extra_cut(base, p):
    from stage57.veto import revise

    r = dict(
        before=[dict(split=base, review=False)],
        scores=[p],
        evidence=[dict(text=True, consent=False, appendix=False)],
    )
    result = revise(r, ["none"])[0]
    assert result["split"] == int(base and p >= 0.2)
    assert result["split"] <= base
    if base != result["split"]:
        assert result["review"]
    assert revise(r, ["ambiguous"])[0]["split"] == base
    assert revise(r, ["ambiguous"])[0]["review"]
    r["evidence"][0]["text"] = False
    assert revise(r, ["notice"])[0]["split"] == base


def test_same_document_never_counted_twice():
    from audit571 import spec as later

    left, right = [{d["sha256"] for d in s["docs"].values()} for s in (spec(), later())]
    assert not (left & right)
    assert len(right) == 19
    assert sum(d["pages"] for d in later()["docs"].values()) == 122


def test_missing_application_group_is_not_an_improvement():
    from audit54 import score

    s = dict(
        packets=[["A", "B"]], docs={k: dict(pages=1, kind="terms") for k in ["A", "B"]}
    )
    pred = [dict(split=1, review=True)]
    row = dict(packet=1, variant="original", before=pred, after=pred, extra_ocr_pages=0)
    assert not score(s, [row], "original")["checks"]["more_multi"]


def test_replay_follow():
    import audit571

    s = audit571.report()
    assert s["original"]["before"]["docs"] == 19
    assert s["original"]["before"]["review_total"] == 114
    assert audit571.export() == (R / "follow.csv").read_bytes()
    assert s == json.loads((R / "follow-summary.json").read_bytes())


def test_all_recorded_results():
    from audit57 import report, export

    assert report() == json.loads((R / "summary.json").read_bytes())
    assert export() == (R / "boundaries.csv").read_bytes()
