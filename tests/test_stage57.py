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
    for label in ['extra_ms','total_ms']:
        assert durations({'prior_ms':100,label:110})==(100,10,110)
    with pytest.raises(ValueError):
        durations(dict(prior_ms=20,extra_ms=4,total_ms=24))

def test_counterexample_requires_review():
    # A standalone copy with the same title after a notice can still be merged.
    topic='신규전자서비스이용약관'
    flag=attachment([topic+'개정안',topic+'제1조'])[0]
    record=one(1,1,notice=flag)
    assert record['split']==0 and record['review']
