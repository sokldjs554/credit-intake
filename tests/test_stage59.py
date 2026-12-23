import pytest
from stage59.policy import decide, extract
from stage58.policy import signals
from audit59 import spec, validate
from audit58 import rows, R


def pair(a, b, ocr="", **flags):
    signal = signals(a, b)
    signal.update(flags)
    r = dict(
        after=[dict(split=0, review=False)],
        signals=[signal],
        evidence=[dict(text=bool(b), appendix=False)],
        tags=["none"],
    )
    return decide(r, extract([(a, ""), (b, ocr)]))[0]


@pytest.mark.parametrize(
    "b",
    [
        "【서식2】사업계획서",
        "■ [별지 제5호서식] 지급 신청서",
        "[제2호서식]위임장",
        "[붙임 2]기업정보 동의서",
    ],
)
def test_low_score_recovery(b):
    assert pair("[서식1] 신청서", b) == dict(
        split=1, review=True, reason="new_identifier"
    )


@pytest.mark.parametrize(
    "b",
    [
        "【서식2】(뒷면) 신청서",
        "[별지 제3호] 고객용 대출 신청서",
        "작성한 [서식 2] 동의서를 제출",
        "[서식2] 작성예시 대출신청서",
        "[서식1] 지급 신청서",
        "[서식2]를 제출할 때 신청서 첨부",
    ],
)
def test_no_new_cut(b):
    assert pair("[서식1] 지급 신청서", b)["split"] == 0


def test_previous_remembered():
    x = extract([("[서식1] 확인서", ""), ("설명", ""), ("[서식1] 확인서", "")])
    assert not x[-1]["changed"]


def test_scan_review():
    y = pair("본문", "", "[제2호서식] 위임장")
    assert y["review"] and not y["split"]


def test_consent():
    a = "[필수] 신용정보 제공 동의서 (3-3)"
    b = "[필수] 상품 안내 동의서 금융기관 귀중"
    assert pair(a, b)["split"] == 1
    assert pair(a.replace("3-3", "3-2"), b) == dict(
        split=0, review=True, reason="weak_heading"
    )
    assert pair(a, "[필수] 신용정보 제공 동의서 귀중")["split"] == 0


def test_no_hidden_weakening():
    a = "안내"
    b = "[서식2] 신청서"
    assert not pair(a, b, sequence=True)["split"]
    with pytest.raises(ValueError):
        decide(rows(R / "results.jsonl")[0], [])


def test_duplicate_cross_document():
    s = spec()
    assert validate(s) == 82
    docs = list(s["docs"].values())
    docs[-1]["pixels"][0] = docs[0]["pixels"][0]
    with pytest.raises(ValueError):
        validate(s)


def test_real_failures():
    from audit59 import R as root

    log = rows(root / "dev.jsonl")
    expected = {1: [6], 3: [3, 4, 5], 6: [4, 8, 9]}
    for n, pages in expected.items():
        rec = log[n - 1]
        for page in pages:
            k = page - 2
            assert rec["base"]["after"][k]["split"] == 0
            assert rec["base"]["after"][k]["review"] == (n == 6)
            assert rec["after"][k]["review"] and rec["after"][k]["split"] == 1
    assert all(log[5]["base"]["fast"][p - 2]["reason"] == "low_score" for p in (8, 9))


def test_audit_and_controls():
    from check59 import check

    result = check()
    g = result["groups"]
    assert result["passes"]
    assert g["dev_original"]["after"]["silent"] == 0
    assert (
        g["test_original"]["after"]["fn"],
        g["test_original"]["after"]["silent"],
    ) == (17, 9)
    assert g["test_original"]["after"]["exact_docs"] == 32
    assert g["test_original"]["after"]["review"] == 44
    f = g["test_original_financial"]["after"]
    assert f["cut_copy"] == f["cut_consent"] == 0
    assert f["exact_docs"] == 2 and f["silent"] == 4
    assert g["test_reordered"]["after"]["exact_docs"] == 34


@pytest.mark.parametrize("error", ["changed", "repeat", "order", "duration"])
def test_bad_records(tmp_path, error):
    import json
    from audit59 import R as root, process

    for name in ["dev", "dev-ms", "test", "test-ms"]:
        data = rows(root / (name + ".jsonl"))
        if name == "test":
            if error == "changed":
                data[0]["after"][0]["split"] ^= 1
            if error == "repeat":
                data[14]["obs"][0]["marker"] = not data[14]["obs"][0]["marker"]
            if error == "order":
                data.reverse()
        if error == "duration" and name == "test-ms":
            data[0]["total_ms"] += 1
        (tmp_path / (name + ".jsonl")).write_bytes(
            "".join(json.dumps(d) + "\n" for d in data).encode()
        )
    with pytest.raises(ValueError):
        process(tmp_path)
