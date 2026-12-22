from stage55.context import refine
import pytest
from audit55 import spec, report, rows, R, export, json
from manual55 import compare


def test_context():
    text = [
        ("영업점보관용 자금이체 신청서", ""),
        ("신분증복사란", ""),
        ("자금이체 신청서 고객보관용", ""),
    ]
    base = [dict(split=1, reason="visual107", review=False, flags=[]) for _ in range(2)]
    out = refine(text, {}, base)
    assert [v["split"] for v in out] == [0, 0]
    assert all(v["review"] for v in out)
    assert all(v["split"] and not v["flags"] for v in base)
    with pytest.raises(ValueError):
        refine(text, {}, base[:1])


def test_review_every_cut():
    base = [dict(split=1, reason="visual107", review=False, flags=[])]
    r = refine([("가나다라공사", ""), ("바다산업은행", "")], {}, base)[0]
    assert r["split"] and r["review"] and "proposed_start" in r["flags"]
    base[0]["split"] = 0
    assert refine([("", ""), ("", "")], {}, base)[0]["review"]


def test_quarantine_and_replay():
    r = report()
    assert r == json.loads((R / "summary.json").read_bytes())
    assert r["original"]["after"]["docs"] == 11
    assert r["original"]["after"]["multi"] == 4
    assert r["original"]["after"]["pages"] == 43
    assert r["versions_original"]["after"]["pages"] == 12
    assert r["original"]["after"]["detail"][0]["packet"] == 2
    assert export() == (R / "boundaries.csv").read_bytes()


def test_manual_immutable(tmp_path):
    for invalid in ([1], [4, 3], [3, 3], [12], [True]):
        with pytest.raises(ValueError):
            compare(2, invalid, tmp_path)
    a = compare(2, [4, 6], tmp_path)
    assert a["내 판단"] == [4, 6] and a["기준"] == [5, 7]
    with pytest.raises(FileExistsError):
        compare(2, [5, 7], tmp_path)


def test_missing_replay(tmp_path):
    (tmp_path / "test.jsonl").write_bytes((R / "test.jsonl").read_bytes())
    (tmp_path / "repeat.jsonl").write_text("")
    with pytest.raises(ValueError):
        report(tmp_path)
