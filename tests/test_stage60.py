import json
from pathlib import Path
import pytest
from audit60 import spec, measure, process, validate, R
from check60 import check
from stage60.policy import fields, decide


def predict(first, second, short="", wide="", **over):
    f = fields([(first, ""), (second, short)], {1: wide})
    r = dict(
        after=[dict(split=0, review=False, reason="unchanged")],
        obs=[dict(citation=False, signed_before=False, new_title=False)],
        base=dict(
            tags=["none"],
            signals=[dict(back=False, sequence=False, terms=False, **over)],
            scores=[0.1],
            expanded=[0.12],
        ),
    )
    return decide(r, f)[0]


def test_independent_consent():
    y = predict("여신신청서 본인 서명", "정보동의서 금융기관 귀중")
    assert y["split"] and y["review"] and y["reason"] == "new_consent"


@pytest.mark.parametrize(
    "title",
    [
        "고객용 상품설명서",
        "뒤쪽 정보동의서 귀중",
        "대출신청서",
        "2/3쪽 정보동의서 귀중",
    ],
)
def test_protect(title):
    assert not predict("대출신청서 서명", title)["split"]


def test_scan():
    y = predict("", "", "[서식 2]", "[서식 2] 지원 신청서")
    assert y["reason"] == "scan_number" and y["review"]
    assert not predict("", "", "[서식 1]", "[서식 2] 지원 신청서")["split"]
    assert not predict("", "", "[서식 2]", "[서식 2]")["split"]
    assert predict("", "")["level"] == 5


def test_private_text():
    assert "임의테스트" not in json.dumps(
        fields([("임의테스트", ""), ("임의테스트", "")], {}), ensure_ascii=False
    )


def test_denominators():
    docs = [dict(key="a", kind="other", pages=2), dict(key="b", kind="other", pages=1)]
    y = [dict(split=1, review=True), dict(split=0, review=False)]
    c, _ = measure(docs, y)
    assert (c["fn"], c["silent"], c["fp"], c["silent_fp"], c["exact_docs"]) == (
        1,
        1,
        1,
        0,
        0,
    )
    y[-1]["review"] = True
    c, _ = measure(docs, y)
    assert c["silent"] == 0 and c["fn"] == 1


def test_holdout():
    s = spec()
    assert validate(s) == 64 and len(s["docs"]) == 40
    assert s["tracks"][:3] == ["bank", "guarantee", "insurance"]
    d = list(s["docs"].values())
    d[1]["pixels"][0] = d[0]["pixels"][0]
    with pytest.raises(ValueError):
        validate(s)


def test_missing(tmp_path):
    for name in ("timing.jsonl", "predictions.jsonl"):
        (tmp_path / name).write_bytes(b"")
    with pytest.raises(ValueError):
        process(tmp_path)


def test_frozen():
    g = check()["groups"]
    assert g["dev"]["after"]["silent"] == 0
    assert g["original"]["after"]["docs"] == 40
    assert g["original_financial"]["after"]["docs"] == 10
    assert g["original_financial"]["after"]["silent"] == 1
    assert g["original"]["before"]["fp"] == g["original"]["after"]["fp"]


def test_gunsan_union():
    from audit53 import rows
    from audit59 import spec as dev

    s = dev()
    for row in rows(R / "predictions.jsonl"):
        i = row["packet"]
        if row["variant"] != "dev" or i not in (10, 12, 13):
            continue
        docs = [dict(s["docs"][k], key=k) for k in s["packets"][i - 1]]
        assert measure(docs, row["rec"]["after"])[0]["exact_docs"] == 0
        assert measure(docs, row["after"])[0]["exact_docs"] == len(docs)


@pytest.mark.parametrize("variant", ["original", "jpeg", "reordered", "reg", "dev"])
def test_queue_matches_frozen_sweep(variant):
    import csv
    from stage60.review import worklist
    from audit53 import rows

    for row in csv.DictReader((R / "risk.csv").read_text().splitlines()):
        if row["group"] != variant:
            continue
        result = worklist(rows(R / "predictions.jsonl"), variant, int(row["min_level"]))
        assert len(result) == int(row["review"])
        assert all(a[0] >= b[0] for a, b in zip(result, result[1:]))
